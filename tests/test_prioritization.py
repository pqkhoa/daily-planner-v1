from planner.models import PriorityLevel, Task
from planner.prioritization import infer_batch_tag_from_title, priority_score, sort_tasks_by_priority


def test_priority_sort_prefers_importance_then_urgency() -> None:
    low = Task(title="low", estimate_minutes=30, importance=PriorityLevel.low, urgency=PriorityLevel.low)
    high = Task(title="high", estimate_minutes=30, importance=PriorityLevel.high, urgency=PriorityLevel.medium)
    ordered = sort_tasks_by_priority([low, high])
    assert ordered[0].title == "high"
    assert priority_score(high) > priority_score(low)


def test_infer_batch_tag_from_title() -> None:
    assert infer_batch_tag_from_title("Reply to inbox") == "email"
    assert infer_batch_tag_from_title("Prepare meeting notes") == "meeting"
