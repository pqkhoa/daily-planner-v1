from __future__ import annotations

from collections import defaultdict

from planner.models import Task


def priority_score(task: Task) -> float:
    """
    Weighted score: importance > urgency.
    """
    return (task.importance * 3.0) + (task.urgency * 2.0)


def sort_tasks_by_priority(tasks: list[Task]) -> list[Task]:
    return sorted(tasks, key=priority_score, reverse=True)


def group_tasks_by_batch_tag(tasks: list[Task]) -> dict[str, list[Task]]:
    grouped: dict[str, list[Task]] = defaultdict(list)
    for task in tasks:
        key = task.batch_tag.strip().lower() if task.batch_tag else "unbatched"
        grouped[key].append(task)
    return dict(grouped)


def infer_batch_tag_from_title(title: str) -> str | None:
    lowered = title.lower()
    keyword_map: dict[str, tuple[str, ...]] = {
        "email": ("email", "inbox", "reply", "follow up"),
        "meeting": ("meeting", "sync", "standup", "1:1"),
        "coding": ("code", "bug", "fix", "implement", "refactor"),
        "review": ("review", "approve", "feedback", "pr"),
        "planning": ("plan", "roadmap", "prioritize", "strategy"),
        "docs": ("doc", "writeup", "documentation", "notes"),
        "admin": ("invoice", "expense", "admin", "timesheet"),
    }
    for tag, words in keyword_map.items():
        if any(word in lowered for word in words):
            return tag
    return None
