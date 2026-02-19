from datetime import date, datetime

from planner.models import PriorityLevel, Task
from planner.scheduler import TimeWindow, auto_schedule_tasks, default_workday_windows, subtract_busy_windows


def test_auto_schedule_moves_extra_task_to_unscheduled() -> None:
    windows = default_workday_windows(date.today(), start_hour=9, end_hour=10)  # 60 minutes total
    t1 = Task(id=1, title="task1", estimate_minutes=40, importance=PriorityLevel.high)
    t2 = Task(id=2, title="task2", estimate_minutes=40, importance=PriorityLevel.medium)
    blocks, unscheduled = auto_schedule_tasks([t1, t2], windows, max_block_minutes=60)
    assert len(blocks) >= 1
    assert len(unscheduled) == 1


def test_auto_schedule_does_not_leave_partial_blocks_for_unscheduled_task() -> None:
    windows = default_workday_windows(date.today(), start_hour=9, end_hour=10)  # 60 minutes total
    chunked = Task(id=1, title="chunked", estimate_minutes=90, importance=PriorityLevel.high)
    blocks, unscheduled = auto_schedule_tasks([chunked], windows, max_block_minutes=60)
    assert len(unscheduled) == 1
    assert blocks == []


def test_subtract_busy_windows_from_workday() -> None:
    free = [TimeWindow(start=datetime(2026, 1, 1, 9, 0), end=datetime(2026, 1, 1, 17, 0))]
    busy = [TimeWindow(start=datetime(2026, 1, 1, 12, 0), end=datetime(2026, 1, 1, 13, 0))]
    result = subtract_busy_windows(free, busy)
    assert len(result) == 2
    assert result[0].start.hour == 9 and result[0].end.hour == 12
    assert result[1].start.hour == 13 and result[1].end.hour == 17
