from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Iterable

from planner.models import Goal, PriorityLevel, ScheduleBlock, Task, TaskStatus, TriageDecision, WeeklyIntent

DB_PATH = Path(__file__).resolve().parents[1] / "daily_planner.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_connection()) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                estimate_minutes INTEGER NOT NULL,
                urgency INTEGER NOT NULL,
                importance INTEGER NOT NULL,
                effort INTEGER NOT NULL,
                batch_tag TEXT,
                triage TEXT NOT NULL,
                status TEXT NOT NULL,
                planned_for_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS schedule_blocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                start_ts TEXT NOT NULL,
                end_ts TEXT NOT NULL,
                source TEXT NOT NULL,
                FOREIGN KEY(task_id) REFERENCES tasks(id)
            );

            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                is_active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS weekly_intents (
                week_start_date TEXT PRIMARY KEY,
                top_goals TEXT NOT NULL DEFAULT '',
                must_do_tasks TEXT NOT NULL DEFAULT '',
                planned_capacity_minutes INTEGER NOT NULL DEFAULT 0,
                committed_minutes INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT ''
            );
            """
        )
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN goal_id INTEGER")
        except sqlite3.OperationalError:
            pass
        conn.commit()


def _row_to_task(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        title=row["title"],
        estimate_minutes=row["estimate_minutes"],
        urgency=PriorityLevel(row["urgency"]),
        importance=PriorityLevel(row["importance"]),
        batch_tag=row["batch_tag"],
        goal_id=row["goal_id"] if "goal_id" in row.keys() else None,
        triage=TriageDecision(row["triage"]),
        status=TaskStatus(row["status"]),
        planned_for_date=date.fromisoformat(row["planned_for_date"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _row_to_schedule_block(row: sqlite3.Row) -> ScheduleBlock:
    return ScheduleBlock(
        id=row["id"],
        task_id=row["task_id"],
        start_ts=datetime.fromisoformat(row["start_ts"]),
        end_ts=datetime.fromisoformat(row["end_ts"]),
        source=row["source"],
    )


def create_task(task: Task) -> Task:
    now = datetime.now(UTC).isoformat()
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks
            (title, estimate_minutes, urgency, importance, effort, batch_tag, goal_id, triage, status, planned_for_date, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.title,
                task.estimate_minutes,
                int(task.urgency),
                int(task.importance),
                2,
                task.batch_tag,
                task.goal_id,
                task.triage.value,
                task.status.value,
                task.planned_for_date.isoformat(),
                now,
                now,
            ),
        )
        conn.commit()
        task.id = int(cursor.lastrowid)
        task.created_at = datetime.fromisoformat(now)
        task.updated_at = datetime.fromisoformat(now)
        return task


def update_task(task_id: int, **fields: object) -> Task | None:
    if not fields:
        return get_task(task_id)
    allowed = {
        "title",
        "estimate_minutes",
        "urgency",
        "importance",
        "batch_tag",
        "goal_id",
        "triage",
        "status",
        "planned_for_date",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_task(task_id)

    normalized: dict[str, object] = {}
    for key, value in updates.items():
        if isinstance(value, EnumLike):
            normalized[key] = value.value
        elif isinstance(value, date):
            normalized[key] = value.isoformat()
        else:
            normalized[key] = value
    normalized["updated_at"] = datetime.now(UTC).isoformat()

    set_clause = ", ".join(f"{key} = ?" for key in normalized.keys())
    params = list(normalized.values()) + [task_id]
    with closing(get_connection()) as conn:
        conn.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", params)
        conn.commit()
    return get_task(task_id)


class EnumLike:
    value: object


def get_task(task_id: int) -> Task | None:
    with closing(get_connection()) as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return None
        return _row_to_task(row)


def list_tasks(for_date: date | None = None, include_deleted: bool = False) -> list[Task]:
    query = "SELECT * FROM tasks"
    params: list[object] = []
    clauses: list[str] = []
    if for_date:
        clauses.append("planned_for_date = ?")
        params.append(for_date.isoformat())
    if not include_deleted:
        clauses.append("status != ?")
        params.append(TaskStatus.deleted.value)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY planned_for_date ASC, id DESC"
    with closing(get_connection()) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_task(row) for row in rows]


def list_tasks_between(
    start_date: date,
    end_date: date,
    statuses: list[TaskStatus] | None = None,
) -> list[Task]:
    query = "SELECT * FROM tasks WHERE planned_for_date BETWEEN ? AND ?"
    params: list[object] = [start_date.isoformat(), end_date.isoformat()]
    if statuses:
        placeholders = ", ".join("?" for _ in statuses)
        query += f" AND status IN ({placeholders})"
        params.extend([s.value for s in statuses])
    query += " ORDER BY planned_for_date ASC, id DESC"
    with closing(get_connection()) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_task(row) for row in rows]


def list_backlog() -> list[Task]:
    with closing(get_connection()) as conn:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE status = ? ORDER BY id DESC",
            (TaskStatus.backlog.value,),
        ).fetchall()
    return [_row_to_task(row) for row in rows]


def rollover_incomplete(from_date: date, to_date: date) -> int:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            """
            UPDATE tasks
            SET planned_for_date = ?, status = ?, updated_at = ?
            WHERE planned_for_date = ?
              AND status IN (?, ?)
            """,
            (
                to_date.isoformat(),
                TaskStatus.backlog.value,
                datetime.now(UTC).isoformat(),
                from_date.isoformat(),
                TaskStatus.pending.value,
                TaskStatus.scheduled.value,
            ),
        )
        conn.commit()
        return cursor.rowcount


def add_schedule_blocks(blocks: Iterable[ScheduleBlock]) -> None:
    payload = [
        (
            b.task_id,
            b.start_ts.isoformat(),
            b.end_ts.isoformat(),
            b.source,
        )
        for b in blocks
    ]
    if not payload:
        return
    with closing(get_connection()) as conn:
        conn.executemany(
            """
            INSERT INTO schedule_blocks (task_id, start_ts, end_ts, source)
            VALUES (?, ?, ?, ?)
            """,
            payload,
        )
        conn.commit()


def list_schedule_blocks(for_date: date) -> list[ScheduleBlock]:
    with closing(get_connection()) as conn:
        rows = conn.execute(
            """
            SELECT * FROM schedule_blocks
            WHERE date(start_ts) = ?
            ORDER BY start_ts ASC
            """,
            (for_date.isoformat(),),
        ).fetchall()
    return [_row_to_schedule_block(row) for row in rows]


def clear_schedule_blocks(for_date: date) -> None:
    with closing(get_connection()) as conn:
        conn.execute(
            "DELETE FROM schedule_blocks WHERE date(start_ts) = ?",
            (for_date.isoformat(),),
        )
        conn.commit()


def create_goal(name: str, description: str | None = None) -> Goal:
    with closing(get_connection()) as conn:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO goals (name, description, is_active) VALUES (?, ?, 1)",
            (name.strip(), (description or "").strip() or None),
        )
        conn.commit()
        if cursor.lastrowid:
            return Goal(id=int(cursor.lastrowid), name=name.strip(), description=description, is_active=True)
        row = conn.execute("SELECT * FROM goals WHERE name = ?", (name.strip(),)).fetchone()
        return Goal(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            is_active=bool(row["is_active"]),
        )


def list_goals(active_only: bool = True) -> list[Goal]:
    query = "SELECT * FROM goals"
    if active_only:
        query += " WHERE is_active = 1"
    query += " ORDER BY name ASC"
    with closing(get_connection()) as conn:
        rows = conn.execute(query).fetchall()
    return [
        Goal(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            is_active=bool(row["is_active"]),
        )
        for row in rows
    ]


def upsert_weekly_intent(intent: WeeklyIntent) -> None:
    with closing(get_connection()) as conn:
        conn.execute(
            """
            INSERT INTO weekly_intents (
                week_start_date,
                top_goals,
                must_do_tasks,
                planned_capacity_minutes,
                committed_minutes,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(week_start_date) DO UPDATE SET
                top_goals = excluded.top_goals,
                must_do_tasks = excluded.must_do_tasks,
                planned_capacity_minutes = excluded.planned_capacity_minutes,
                committed_minutes = excluded.committed_minutes,
                notes = excluded.notes
            """,
            (
                intent.week_start_date.isoformat(),
                intent.top_goals,
                intent.must_do_tasks,
                intent.planned_capacity_minutes,
                intent.committed_minutes,
                intent.notes,
            ),
        )
        conn.commit()


def get_weekly_intent(week_start_date: date) -> WeeklyIntent:
    with closing(get_connection()) as conn:
        row = conn.execute(
            "SELECT * FROM weekly_intents WHERE week_start_date = ?",
            (week_start_date.isoformat(),),
        ).fetchone()
    if not row:
        return WeeklyIntent(week_start_date=week_start_date)
    return WeeklyIntent(
        week_start_date=date.fromisoformat(row["week_start_date"]),
        top_goals=row["top_goals"],
        must_do_tasks=row["must_do_tasks"],
        planned_capacity_minutes=row["planned_capacity_minutes"],
        committed_minutes=row["committed_minutes"],
        notes=row["notes"],
    )
