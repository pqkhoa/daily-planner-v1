from __future__ import annotations

from datetime import date, datetime, timedelta

import streamlit as st
from dotenv import load_dotenv

from integrations.outlook_graph import OutlookGraphClient, parse_graph_datetime
from planner.models import PriorityLevel, Task, TaskStatus, TriageDecision, WeeklyIntent, initial_status_for_triage
from planner.prioritization import (
    group_tasks_by_batch_tag,
    infer_batch_tag_from_title,
    priority_score,
    sort_tasks_by_priority,
)
from planner.scheduler import (
    TimeWindow,
    auto_schedule_tasks,
    build_daily_summary,
    default_workday_windows,
    split_task_minutes,
    subtract_busy_windows,
)
from planner.storage import (
    add_schedule_blocks,
    clear_schedule_blocks,
    create_goal,
    create_task,
    init_db,
    list_backlog,
    list_goals,
    list_schedule_blocks,
    list_tasks,
    list_tasks_between,
    get_weekly_intent,
    rollover_incomplete,
    upsert_weekly_intent,
    update_task,
)

st.set_page_config(page_title="Daily Planner", layout="wide")
load_dotenv()
init_db()


def _priority_label(value: PriorityLevel) -> str:
    return {PriorityLevel.low: "Low", PriorityLevel.medium: "Medium", PriorityLevel.high: "High"}[value]


def _build_windows_from_outlook(target_date: date) -> list[TimeWindow]:
    client = OutlookGraphClient()
    windows = default_workday_windows(target_date)
    if not client.enabled:
        return windows
    try:
        events = client.get_events(
            start_iso=datetime.combine(target_date, datetime.min.time()).isoformat(),
            end_iso=datetime.combine(target_date + timedelta(days=1), datetime.min.time()).isoformat(),
        )
        busy_windows: list[TimeWindow] = []
        for event in events:
            start_raw = event.get("start", {}).get("dateTime")
            end_raw = event.get("end", {}).get("dateTime")
            if not start_raw or not end_raw:
                continue
            busy_windows.append(TimeWindow(start=parse_graph_datetime(start_raw), end=parse_graph_datetime(end_raw)))
        windows = subtract_busy_windows(windows, busy_windows)
    except Exception:
        st.warning("Outlook sync is unavailable right now. Using default workday windows.")
    return windows


def _mock_busy_windows(target_date: date) -> list[TimeWindow]:
    return [
        TimeWindow(
            start=datetime.combine(target_date, datetime.min.time()).replace(hour=10, minute=0),
            end=datetime.combine(target_date, datetime.min.time()).replace(hour=10, minute=30),
        ),
        TimeWindow(
            start=datetime.combine(target_date, datetime.min.time()).replace(hour=12, minute=0),
            end=datetime.combine(target_date, datetime.min.time()).replace(hour=13, minute=0),
        ),
        TimeWindow(
            start=datetime.combine(target_date, datetime.min.time()).replace(hour=15, minute=0),
            end=datetime.combine(target_date, datetime.min.time()).replace(hour=15, minute=30),
        ),
    ]


def _review_range(reference_date: date, period: str) -> tuple[date, date]:
    if period == "Daily":
        return reference_date, reference_date
    if period == "Weekly":
        start = reference_date - timedelta(days=reference_date.weekday())
        return start, start + timedelta(days=6)
    start = reference_date.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1)
    else:
        next_month = start.replace(month=start.month + 1)
    return start, next_month - timedelta(days=1)


def _week_start(reference_date: date) -> date:
    return reference_date - timedelta(days=reference_date.weekday())


def _inject_styles(theme_mode: str) -> None:
    if theme_mode == "Light":
        card_bg = "rgba(30, 30, 30, 0.03)"
        border = "rgba(100, 100, 100, 0.2)"
        title_color = "#0f172a"
        sticky_bg = "rgba(255, 255, 255, 0.92)"
    elif theme_mode == "Dark":
        card_bg = "rgba(255, 255, 255, 0.04)"
        border = "rgba(180, 180, 180, 0.22)"
        title_color = "#f8fafc"
        sticky_bg = "rgba(17, 17, 17, 0.88)"
    else:
        card_bg = "rgba(49, 51, 63, 0.08)"
        border = "rgba(128, 128, 128, 0.2)"
        title_color = "inherit"
        sticky_bg = "rgba(20, 20, 20, 0.12)"

    st.markdown(
        f"""
        <style>
        .block-container {{padding-top: 2.2rem; padding-bottom: 1.2rem;}}
        h1 {{
            font-size: 2rem !important;
            font-weight: 700 !important;
            letter-spacing: 0.2px;
            margin-bottom: 0.2rem !important;
            color: {title_color};
        }}
        div[data-testid="stMetric"] {{
            background-color: {card_bg};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 10px 14px;
        }}
        .planner-card {{
            border: 1px solid {border};
            border-radius: 12px;
            padding: 14px;
            margin-bottom: 10px;
        }}
        .sticky-top {{
            position: sticky;
            top: 0.5rem;
            z-index: 100;
            background: {sticky_bg};
            backdrop-filter: blur(8px);
            border: 1px solid {border};
            border-radius: 12px;
            padding: 10px;
            margin-bottom: 10px;
        }}
        .status-chip {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.82rem;
            margin-right: 6px;
            margin-bottom: 6px;
            border: 1px solid {border};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

def _status_counts(tasks: list[Task]) -> dict[TaskStatus, int]:
    counts = {status: 0 for status in TaskStatus}
    for task in tasks:
        counts[task.status] += 1
    return counts


def _render_planner_screen(
    plan_date: date,
    goal_name_to_id: dict[str, int],
    goal_options: list[str],
    use_mock_outlook: bool,
) -> None:
    all_today = list_tasks(for_date=plan_date)
    active_today = [t for t in all_today if t.status in {TaskStatus.pending, TaskStatus.scheduled}]
    windows = _build_windows_from_outlook(plan_date)
    if use_mock_outlook:
        windows = subtract_busy_windows(windows, _mock_busy_windows(plan_date))
    summary = build_daily_summary(active_today, windows)

    st.markdown('<div class="sticky-top">', unsafe_allow_html=True)
    top_left, top_mid, top_right, top_action = st.columns([1, 1, 1, 1.2])
    top_left.metric("Planned", summary.planned_minutes)
    top_mid.metric("Available", summary.available_minutes)
    top_right.metric("Cap (75%)", summary.cap_minutes)
    if top_action.button("Auto-schedule Today", use_container_width=True):
        clear_schedule_blocks(plan_date)
        blocks, unscheduled = auto_schedule_tasks(active_today, windows, max_block_minutes=60)
        if blocks:
            add_schedule_blocks(blocks)
            scheduled_task_ids = {block.task_id for block in blocks}
            for task in active_today:
                if task.id in scheduled_task_ids:
                    update_task(task.id or -1, status=TaskStatus.scheduled)
        for task in unscheduled:
            update_task(task.id or -1, status=TaskStatus.backlog, planned_for_date=plan_date + timedelta(days=1))
        st.success(f"Scheduled {len(blocks)} block(s), deferred {len(unscheduled)} task(s).")
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
    if summary.overloaded:
        st.warning("Overloaded day: use replan actions to defer or split tasks.")
    if use_mock_outlook:
        st.info("Mock Outlook mode ON: meetings at 10:00, 12:00, 15:00.")
    counts = _status_counts(all_today)
    st.markdown(
        (
            f'<span class="status-chip">Pending: {counts[TaskStatus.pending]}</span>'
            f'<span class="status-chip">Scheduled: {counts[TaskStatus.scheduled]}</span>'
            f'<span class="status-chip">Completed: {counts[TaskStatus.completed]}</span>'
            f'<span class="status-chip">Backlog: {counts[TaskStatus.backlog]}</span>'
        ),
        unsafe_allow_html=True,
    )

    main_left, main_right = st.columns([1, 2.2])
    with main_left:
        st.markdown('<div class="planner-card">', unsafe_allow_html=True)
        st.subheader("Quick Capture")
        if st.button("Carry over yesterday", use_container_width=True):
            moved = rollover_incomplete(plan_date - timedelta(days=1), plan_date)
            st.success(f"Moved {moved} task(s) from yesterday.")

        with st.form("new_task_form", clear_on_submit=True):
            title = st.text_input("Task title")
            row_a, row_b = st.columns(2)
            estimate = row_a.number_input("Min", min_value=5, max_value=480, step=5, value=30)
            triage = row_b.selectbox("Triage", [t.value for t in TriageDecision], index=0)
            row_c, row_d = st.columns(2)
            urgency = row_c.selectbox("Urgency", [1, 2, 3], index=1, format_func=lambda v: ["Low", "Med", "High"][v - 1])
            importance = row_d.selectbox("Importance", [1, 2, 3], index=1, format_func=lambda v: ["Low", "Med", "High"][v - 1])
            with st.expander("More options"):
                suggested_batch = infer_batch_tag_from_title(title.strip()) or ""
                batch_tag = st.text_input("Batch", value=suggested_batch, placeholder="email, coding, meetings")
                selected_goal = st.selectbox("Goal", goal_options, index=0)
            submitted = st.form_submit_button("Add task", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

        if submitted:
            if not title.strip():
                st.error("Task title is required.")
            else:
                create_task(
                    Task(
                        title=title.strip(),
                        estimate_minutes=int(estimate),
                        urgency=PriorityLevel(urgency),
                        importance=PriorityLevel(importance),
                        batch_tag=(batch_tag.strip() or None) if "batch_tag" in locals() else None,
                        goal_id=goal_name_to_id.get(selected_goal) if "selected_goal" in locals() else None,
                        triage=TriageDecision(triage),
                        planned_for_date=plan_date,
                        status=initial_status_for_triage(TriageDecision(triage)),
                    )
                )
                st.success("Task added.")
                st.rerun()

    with main_right:
        st.subheader("Today Board")
        st.caption("Keyboard-first: Tab, Shift+Tab, arrows, Enter. Save once after edits.")
        view = st.radio("View", ["Active", "Completed", "Backlog", "All"], horizontal=True, label_visibility="collapsed")
        filtered_tasks = all_today
        if view == "Active":
            filtered_tasks = [t for t in all_today if t.status in {TaskStatus.pending, TaskStatus.scheduled}]
        elif view == "Completed":
            filtered_tasks = [t for t in all_today if t.status == TaskStatus.completed]
        elif view == "Backlog":
            filtered_tasks = [t for t in all_today if t.status == TaskStatus.backlog]

        table_rows = [
            {
                "id": task.id,
                "status": task.status.value,
                "title": task.title,
                "estimate_minutes": task.estimate_minutes,
                "urgency": int(task.urgency),
                "importance": int(task.importance),
                "goal": next((name for name, gid in goal_name_to_id.items() if gid == task.goal_id), "No goal"),
                "batch_tag": task.batch_tag or "",
            }
            for task in filtered_tasks
        ]
        show_batch = st.checkbox("Show batch tag column", value=False)
        column_cfg = {
            "id": st.column_config.NumberColumn("ID", disabled=True, width="small"),
            "status": st.column_config.SelectboxColumn("Status", options=[s.value for s in TaskStatus], width="small"),
            "title": st.column_config.TextColumn("Task", width="large"),
            "estimate_minutes": st.column_config.NumberColumn("Mins", min_value=5, max_value=480, step=5, width="small"),
            "urgency": st.column_config.SelectboxColumn("U", options=[1, 2, 3], width="small"),
            "importance": st.column_config.SelectboxColumn("I", options=[1, 2, 3], width="small"),
            "goal": st.column_config.SelectboxColumn("Goal", options=goal_options, width="medium"),
        }
        if show_batch:
            column_cfg["batch_tag"] = st.column_config.TextColumn("Batch", width="small")
        edited_rows = st.data_editor(
            table_rows,
            use_container_width=True,
            hide_index=True,
            column_order=list(column_cfg.keys()),
            column_config=column_cfg,
            key="task_board_editor",
        )
        save_col, quick_done_col = st.columns([1, 1])
        if save_col.button("Save table changes", use_container_width=True):
            for row in edited_rows:
                update_task(
                    int(row["id"]),
                    title=str(row["title"]).strip(),
                    estimate_minutes=int(row["estimate_minutes"]),
                    urgency=PriorityLevel(int(row["urgency"])),
                    importance=PriorityLevel(int(row["importance"])),
                    status=TaskStatus(str(row["status"])),
                    batch_tag=(str(row.get("batch_tag", "")).strip() or None),
                    goal_id=goal_name_to_id.get(str(row["goal"])),
                )
            st.success("Saved.")
            st.rerun()
        if quick_done_col.button("Mark scheduled as completed", use_container_width=True):
            scheduled = [t for t in active_today if t.status == TaskStatus.scheduled]
            for task in scheduled:
                update_task(task.id or -1, status=TaskStatus.completed)
            st.success(f"Completed {len(scheduled)} scheduled task(s).")
            st.rerun()

    st.markdown("### Mid-day Replan")
    action_col1, action_col2, action_col3 = st.columns(3)
    if action_col1.button("Defer lowest priority", use_container_width=True):
        if active_today:
            lowest = min(active_today, key=priority_score)
            update_task(lowest.id or -1, status=TaskStatus.backlog, planned_for_date=plan_date + timedelta(days=1))
            st.success(f"Deferred '{lowest.title}'.")
            st.rerun()
    if action_col2.button("Split newest long task", use_container_width=True):
        if active_today:
            newest = sorted(active_today, key=lambda t: t.id or 0, reverse=True)[0]
            chunks = split_task_minutes(newest.estimate_minutes, max_block_minutes=60)
            if len(chunks) > 1:
                update_task(newest.id or -1, estimate_minutes=chunks[0])
                create_task(
                    Task(
                        title=f"{newest.title} (part 2)",
                        estimate_minutes=sum(chunks[1:]),
                        urgency=newest.urgency,
                        importance=newest.importance,
                        batch_tag=newest.batch_tag,
                        goal_id=newest.goal_id,
                        triage=TriageDecision.today,
                        status=TaskStatus.pending,
                        planned_for_date=plan_date,
                    )
                )
                st.success("Task split.")
                st.rerun()
    if action_col3.button("Move newest task to tomorrow", use_container_width=True):
        if active_today:
            newest = sorted(active_today, key=lambda t: t.id or 0, reverse=True)[0]
            update_task(newest.id or -1, status=TaskStatus.backlog, planned_for_date=plan_date + timedelta(days=1))
            st.success(f"Moved '{newest.title}'.")
            st.rerun()

    with st.expander("Details: Priorities, Batches, Schedule, Backlog", expanded=False):
        st.subheader("Prioritized Today")
        sorted_tasks = sort_tasks_by_priority(active_today)
        if not sorted_tasks:
            st.info("No active tasks yet.")
        else:
            for task in sorted_tasks:
                goal_name = next((name for name, gid in goal_name_to_id.items() if gid == task.goal_id), "No goal")
                st.write(
                    f"- **{task.title}** | `{priority_score(task):.1f}` | "
                    f"U:{_priority_label(task.urgency)} I:{_priority_label(task.importance)} | Goal: `{goal_name}`"
                )
        st.subheader("Batch Groups")
        grouped = group_tasks_by_batch_tag(active_today)
        for key, group in grouped.items():
            st.write(f"- `{key}`: {len(group)} task(s), {sum(t.estimate_minutes for t in group)} min")
        st.subheader("Scheduled Blocks")
        blocks = list_schedule_blocks(plan_date)
        if blocks:
            for block in blocks:
                st.write(f"- Task #{block.task_id}: {block.start_ts.strftime('%H:%M')} - {block.end_ts.strftime('%H:%M')}")
        else:
            st.write("No scheduled blocks yet.")
        st.subheader("Backlog")
        backlog_items = list_backlog()
        if backlog_items:
            for item in backlog_items:
                st.write(f"- #{item.id} {item.title} ({item.estimate_minutes} min)")
        else:
            st.write("No backlog items.")


def _render_goals_review_screen(
    reference_date: date,
    goal_name_to_id: dict[str, int],
) -> None:
    st.subheader("Goal Management")
    st.caption("Define your bigger objectives here; tasks should map back to these goals.")
    with st.form("goal_form"):
        goal_name = st.text_input("Goal name", placeholder="Ship phase 1, Improve health, Learn Graph API")
        goal_description = st.text_input("Goal description (optional)")
        add_goal_submitted = st.form_submit_button("Add goal")
    if add_goal_submitted and goal_name.strip():
        create_goal(goal_name.strip(), goal_description.strip() or None)
        st.success("Goal added.")

    if goal_name_to_id:
        st.write("Current goals:")
        for name in sorted(goal_name_to_id.keys()):
            st.write(f"- {name}")
    else:
        st.info("No goals yet. Add your first goal to align daily tasks.")

    st.markdown("---")
    st.subheader("Review")
    st.caption("Use this to check if your daily/weekly/monthly execution was intentional.")
    period = st.selectbox("Review period", ["Daily", "Weekly", "Monthly"], index=1)
    start_date, end_date = _review_range(reference_date, period)
    completed_items = list_tasks_between(start_date, end_date, statuses=[TaskStatus.completed])
    total_completed_minutes = sum(item.estimate_minutes for item in completed_items)
    aligned_completed = [item for item in completed_items if item.goal_id is not None]
    alignment_ratio = (len(aligned_completed) / len(completed_items) * 100) if completed_items else 0.0

    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("Completed tasks", len(completed_items))
    metric2.metric("Completed minutes", total_completed_minutes)
    metric3.metric("Goal alignment", f"{alignment_ratio:.0f}%")
    st.caption(f"Window: {start_date.isoformat()} to {end_date.isoformat()}")

    if completed_items:
        st.write("Completed items:")
        for item in completed_items:
            goal_name = next((name for name, gid in goal_name_to_id.items() if gid == item.goal_id), "No goal")
            st.write(
                f"- {item.planned_for_date.isoformat()} | #{item.id} {item.title} "
                f"({item.estimate_minutes} min) | Goal: `{goal_name}`"
            )
    else:
        st.write("No completed tasks in this period yet.")


def _render_weekly_intent_screen(reference_date: date) -> None:
    week_start = _week_start(reference_date)
    week_end = week_start + timedelta(days=6)
    intent = get_weekly_intent(week_start)

    st.subheader("Weekly Intent")
    st.caption("Set intention first, then let daily planning execute that intention.")
    st.write(f"Week window: `{week_start.isoformat()}` to `{week_end.isoformat()}`")

    with st.form("weekly_intent_form"):
        top_goals = st.text_area(
            "Top 3 goals for this week",
            value=intent.top_goals,
            placeholder="- Ship daily planner v1\n- Build healthy routine\n- Improve prioritization quality",
            height=120,
        )
        must_do_tasks = st.text_area(
            "Must-do tasks this week",
            value=intent.must_do_tasks,
            placeholder="- Finish Outlook free-slot logic\n- Run weekly reflection",
            height=120,
        )
        col1, col2 = st.columns(2)
        planned_capacity_minutes = col1.number_input(
            "Planned capacity (minutes)",
            min_value=0,
            step=30,
            value=int(intent.planned_capacity_minutes),
        )
        committed_minutes = col2.number_input(
            "Current commitments (minutes)",
            min_value=0,
            step=30,
            value=int(intent.committed_minutes),
        )
        notes = st.text_area(
            "Notes",
            value=intent.notes,
            placeholder="What should I say no to this week?",
            height=100,
        )
        save_intent = st.form_submit_button("Save weekly intent")

    if save_intent:
        upsert_weekly_intent(
            WeeklyIntent(
                week_start_date=week_start,
                top_goals=top_goals.strip(),
                must_do_tasks=must_do_tasks.strip(),
                planned_capacity_minutes=int(planned_capacity_minutes),
                committed_minutes=int(committed_minutes),
                notes=notes.strip(),
            )
        )
        st.success("Weekly intent saved.")

    risk = int(committed_minutes) - int(planned_capacity_minutes)
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("Capacity", int(planned_capacity_minutes))
    col_b.metric("Committed", int(committed_minutes))
    col_c.metric("Headroom", int(planned_capacity_minutes) - int(committed_minutes))
    if risk > 0:
        st.warning("You are overcommitted this week. Consider deferring lower-priority work.")
    else:
        st.success("Weekly commitments are within planned capacity.")


screen = st.sidebar.radio("Screen", ["Planner", "Weekly Intent", "Goals & Review"], index=0)
selected_date = st.sidebar.date_input("Reference date", value=date.today())
use_mock_outlook = st.sidebar.checkbox("Mock Outlook busy windows", value=False)
theme_mode = st.sidebar.selectbox("Theme", ["System", "Light", "Dark"], index=0)
_inject_styles(theme_mode)
st.title("Daily Planner")

goals = list_goals(active_only=True)
goal_name_to_id = {goal.name: goal.id for goal in goals if goal.id is not None}
goal_options = ["No goal"] + sorted(goal_name_to_id.keys())

if screen == "Planner":
    _render_planner_screen(selected_date, goal_name_to_id, goal_options, use_mock_outlook)
elif screen == "Weekly Intent":
    _render_weekly_intent_screen(selected_date)
else:
    _render_goals_review_screen(selected_date, goal_name_to_id)
