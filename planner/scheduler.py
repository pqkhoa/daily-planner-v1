from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from planner.models import DailyPlanSummary, ScheduleBlock, Task
from planner.prioritization import sort_tasks_by_priority


@dataclass
class TimeWindow:
    start: datetime
    end: datetime

    @property
    def minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)


def estimate_available_minutes(free_windows: list[TimeWindow]) -> int:
    return sum(window.minutes for window in free_windows)


def subtract_busy_windows(free_windows: list[TimeWindow], busy_windows: list[TimeWindow]) -> list[TimeWindow]:
    remaining = [TimeWindow(w.start, w.end) for w in free_windows]
    for busy in sorted(busy_windows, key=lambda w: w.start):
        next_remaining: list[TimeWindow] = []
        for free in remaining:
            if busy.end <= free.start or busy.start >= free.end:
                next_remaining.append(free)
                continue
            if busy.start > free.start:
                next_remaining.append(TimeWindow(start=free.start, end=busy.start))
            if busy.end < free.end:
                next_remaining.append(TimeWindow(start=busy.end, end=free.end))
        remaining = [w for w in next_remaining if w.end > w.start]
    return remaining


def split_task_minutes(estimate_minutes: int, max_block_minutes: int = 60) -> list[int]:
    chunks: list[int] = []
    remaining = estimate_minutes
    while remaining > 0:
        chunk = min(remaining, max_block_minutes)
        chunks.append(chunk)
        remaining -= chunk
    return chunks


def build_daily_summary(tasks: list[Task], free_windows: list[TimeWindow], day_cap_ratio: float = 0.75) -> DailyPlanSummary:
    planned = sum(task.estimate_minutes for task in tasks)
    available = estimate_available_minutes(free_windows)
    return DailyPlanSummary(
        plan_date=date.today(),
        available_minutes=available,
        planned_minutes=planned,
        day_cap_ratio=day_cap_ratio,
    )


def auto_schedule_tasks(
    tasks: list[Task],
    free_windows: list[TimeWindow],
    max_block_minutes: int = 60,
) -> tuple[list[ScheduleBlock], list[Task]]:
    scheduled_blocks: list[ScheduleBlock] = []
    unscheduled: list[Task] = []
    mutable_windows = [TimeWindow(w.start, w.end) for w in free_windows]

    for task in sort_tasks_by_priority(tasks):
        cursor_placed = True
        task_blocks: list[ScheduleBlock] = []
        task_windows = [TimeWindow(w.start, w.end) for w in mutable_windows]
        task_chunks = split_task_minutes(task.estimate_minutes, max_block_minutes=max_block_minutes)

        for chunk in task_chunks:
            placed = False
            for window in task_windows:
                if window.minutes < chunk:
                    continue
                start = window.start
                end = start + timedelta(minutes=chunk)
                task_blocks.append(
                    ScheduleBlock(
                        task_id=task.id or -1,
                        start_ts=start,
                        end_ts=end,
                        source="auto",
                    )
                )
                window.start = end
                placed = True
                break
            if not placed:
                cursor_placed = False
                break

        if not cursor_placed:
            unscheduled.append(task)
            continue
        mutable_windows = task_windows
        scheduled_blocks.extend(task_blocks)

    return scheduled_blocks, unscheduled


def default_workday_windows(target_date: date, start_hour: int = 9, end_hour: int = 17) -> list[TimeWindow]:
    start_dt = datetime.combine(target_date, time(hour=start_hour))
    end_dt = datetime.combine(target_date, time(hour=end_hour))
    return [TimeWindow(start=start_dt, end=end_dt)]
