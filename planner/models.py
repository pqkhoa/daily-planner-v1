from __future__ import annotations

from datetime import UTC, date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    pending = "pending"
    scheduled = "scheduled"
    completed = "completed"
    backlog = "backlog"
    deleted = "deleted"


class PriorityLevel(int, Enum):
    low = 1
    medium = 2
    high = 3


class TriageDecision(str, Enum):
    today = "today"
    backlog = "backlog"
    delete = "delete"


class Task(BaseModel):
    id: Optional[int] = None
    title: str = Field(min_length=1, max_length=200)
    estimate_minutes: int = Field(gt=0, le=8 * 60)
    urgency: PriorityLevel = PriorityLevel.medium
    importance: PriorityLevel = PriorityLevel.medium
    batch_tag: Optional[str] = Field(default=None, max_length=60)
    goal_id: Optional[int] = None
    triage: TriageDecision = TriageDecision.today
    status: TaskStatus = TaskStatus.pending
    planned_for_date: date = Field(default_factory=date.today)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ScheduleBlock(BaseModel):
    id: Optional[int] = None
    task_id: int
    start_ts: datetime
    end_ts: datetime
    source: str = "auto"


class Goal(BaseModel):
    id: Optional[int] = None
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=300)
    is_active: bool = True


class WeeklyIntent(BaseModel):
    week_start_date: date
    top_goals: str = ""
    must_do_tasks: str = ""
    planned_capacity_minutes: int = 0
    committed_minutes: int = 0
    notes: str = ""


class DailyPlanSummary(BaseModel):
    plan_date: date
    available_minutes: int
    planned_minutes: int
    day_cap_ratio: float = 0.75

    @property
    def cap_minutes(self) -> int:
        return int(self.available_minutes * self.day_cap_ratio)

    @property
    def overloaded(self) -> bool:
        return self.planned_minutes > self.cap_minutes


def initial_status_for_triage(triage: TriageDecision) -> TaskStatus:
    if triage == TriageDecision.backlog:
        return TaskStatus.backlog
    if triage == TriageDecision.delete:
        return TaskStatus.deleted
    return TaskStatus.pending
