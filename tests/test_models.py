from planner.models import TriageDecision, TaskStatus, initial_status_for_triage


def test_initial_status_for_triage_mappings() -> None:
    assert initial_status_for_triage(TriageDecision.today) == TaskStatus.pending
    assert initial_status_for_triage(TriageDecision.backlog) == TaskStatus.backlog
    assert initial_status_for_triage(TriageDecision.delete) == TaskStatus.deleted
