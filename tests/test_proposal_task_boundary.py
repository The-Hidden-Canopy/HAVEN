"""Task lifecycle acceptance and dependency boundaries with synthetic stores."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from haven.application import TaskService
from haven.domains.projects import ProjectStore
from haven.domains.tasks import BLOCKED, PROPOSED, TASK_TRANSITIONS, TaskStore
from haven.domains.tasks.store import task_from_dict, task_to_dict
from haven.ontology.store import OntologyStore
from haven.resources.store import ResourceStore


NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
SCOPE = "scope:synthetic"


@pytest.fixture
def task_service(tmp_path):
    events = []
    store = TaskStore(tmp_path / "tasks.db")
    service = TaskService(store=store, projects=ProjectStore(tmp_path / "projects.db"),
                          resources=ResourceStore(tmp_path / "resources.db"),
                          ontology=OntologyStore(tmp_path / "ontology.db"), clock=lambda: NOW,
                          event_listener=lambda before, after: events.append((before, after)))
    return service, store, events


def create(service, title, **kwargs):
    result = service.create((SCOPE,), scope_id=SCOPE, title=title, created_by="synthetic-owner", **kwargs)
    assert result["ok"]
    return result["task"]


@pytest.mark.parametrize("terminal_state", ["done", "cancelled"])
def test_terminal_creation_and_proposal_completion_require_real_transitions(task_service, terminal_state):
    service, store, events = task_service
    denied = service.create((SCOPE,), scope_id=SCOPE, title="Synthetic", created_by="synthetic-owner", state=terminal_state)
    assert not denied["ok"] and store.list_visible((SCOPE,)) == () and events == []
    proposal = create(service, "Proposed work", state="proposed")
    denied = service.complete((SCOPE,), proposal["task_id"], expected_revision=proposal["revision"])
    assert not denied["ok"] and store.get(proposal["task_id"]).state == "proposed"
    assert [(before.state if before else None, after.state) for before, after in events] == [(None, "proposed")]


def test_dependency_changes_never_accept_a_proposal(task_service):
    service, store, _ = task_service
    first = create(service, "Prerequisite")
    proposal = create(service, "Unaccepted proposal", state="proposed", due_at=NOW + timedelta(hours=1),
                      dependency_ids=(first["task_id"],))
    assert proposal["state"] == "proposed"
    assert all(item.source_id != proposal["task_id"] for item in
               service.automation_deadlines((SCOPE,), household_id="synthetic-household"))
    assert service.complete((SCOPE,), first["task_id"], expected_revision=first["revision"])["ok"]
    assert store.get(proposal["task_id"]).state == "proposed"
    second = create(service, "Second prerequisite")
    added = service.add_dependency((SCOPE,), proposal["task_id"], second["task_id"])
    assert added["ok"] and added["task"]["state"] == "proposed"
    removed = service.remove_dependency((SCOPE,), proposal["task_id"], second["task_id"])
    assert removed["ok"] and store.get(proposal["task_id"]).state == "proposed"


def test_explicit_acceptance_remains_blocked_until_dependency_completes(task_service):
    service, store, events = task_service
    prerequisite = create(service, "Prerequisite")
    proposal = create(service, "Proposed work", state="proposed", dependency_ids=(prerequisite["task_id"],))
    assert BLOCKED in TASK_TRANSITIONS[PROPOSED]
    denied = service.update((SCOPE,), proposal["task_id"], expected_revision=proposal["revision"], state="blocked")
    assert not denied["ok"] and store.get(proposal["task_id"]).state == "proposed"
    accepted = service.update((SCOPE,), proposal["task_id"], expected_revision=proposal["revision"], state="open")
    assert accepted["ok"] and accepted["task"]["state"] == "blocked"
    assert not service.complete((SCOPE,), proposal["task_id"], expected_revision=accepted["task"]["revision"])["ok"]
    assert service.complete((SCOPE,), prerequisite["task_id"], expected_revision=prerequisite["revision"])["ok"]
    ready = store.get(proposal["task_id"])
    assert ready.state == "open"
    assert service.complete((SCOPE,), proposal["task_id"], expected_revision=ready.revision,
                            evidence_source="user_declared")["ok"]
    proposal_events = [(before.state if before else None, after.state) for before, after in events
                       if after.task_id == proposal["task_id"]]
    assert proposal_events == [(None, "proposed"), ("proposed", "blocked"), ("blocked", "open"), ("open", "done")]


def test_all_view_includes_both_dated_and_undated_active_tasks(task_service):
    service, _, _ = task_service
    dated = create(service, "Dated", due_at=NOW + timedelta(days=1))
    undated = create(service, "Undated")
    assert {item["task_id"] for item in service.list((SCOPE,), view="all")["tasks"]} == {
        dated["task_id"], undated["task_id"]}
    assert [item["task_id"] for item in service.list((SCOPE,), view="someday")["tasks"]] == [undated["task_id"]]


def test_clearing_and_omitting_assignment_and_due_preserves_revision_and_callbacks(task_service):
    service, store, events = task_service
    task = create(service, "Synthetic task", assignee_person_id="person:synthetic", due_at=NOW + timedelta(days=1))
    omitted = service.update((SCOPE,), task["task_id"], expected_revision=task["revision"], title="Renamed")
    assert omitted["ok"] and omitted["task"]["assignee_person_id"] == "person:synthetic"
    assert omitted["task"]["due_at"] is not None
    stale = service.update((SCOPE,), task["task_id"], expected_revision=task["revision"],
                           assignee_person_id=None, due_at=None)
    assert not stale["ok"] and store.get(task["task_id"]).assignee_person_id == "person:synthetic"
    cleared = service.update((SCOPE,), task["task_id"], expected_revision=omitted["task"]["revision"],
                             assignee_person_id=None, due_at=None)
    assert cleared["ok"] and cleared["task"]["assignee_person_id"] is None and cleared["task"]["due_at"] is None
    assert len(events) == 3 and events[-1][0].assignee_person_id == "person:synthetic"
    assert events[-1][1].assignee_person_id is None


@pytest.mark.parametrize("first,second,third", [
    ("2027-01-15T10:30:00-08:00", "2027-02-15T10:30:00-08:00", "2027-03-15T10:30:00-08:00"),
    ("2027-01-31T10:30:00-08:00", "2027-02-28T10:30:00-08:00", "2027-03-31T10:30:00-08:00"),
    ("2028-01-31T10:30:00-08:00", "2028-02-29T10:30:00-08:00", "2028-03-31T10:30:00-08:00"),
])
def test_monthly_anchor_survives_short_months_and_store_reload(task_service, first, second, third):
    service, store, events = task_service
    task = create(service, "Monthly synthetic task", due_at=datetime.fromisoformat(first), recurrence="monthly")
    completion = service.complete((SCOPE,), task["task_id"], expected_revision=task["revision"])
    assert completion["ok"]
    next_task = completion["next_occurrence"]
    assert next_task["due_at"] == second
    reloaded = TaskStore(store.path).get(next_task["task_id"])
    assert reloaded is not None and reloaded.due_at.isoformat() == second
    following = service.complete((SCOPE,), reloaded.task_id, expected_revision=reloaded.revision)
    assert following["ok"] and following["next_occurrence"]["due_at"] == third
    created_ids = {after.task_id for before, after in events if before is None}
    assert {task["task_id"], next_task["task_id"], following["next_occurrence"]["task_id"]} <= created_ids


def test_changing_monthly_due_time_changes_the_calendar_anchor(task_service):
    service, _, _ = task_service
    task = create(service, "Monthly synthetic task", due_at=datetime.fromisoformat("2027-01-31T10:30:00+00:00"),
                  recurrence="monthly")
    updated = service.update((SCOPE,), task["task_id"], expected_revision=task["revision"],
                             due_at=datetime.fromisoformat("2027-02-15T10:30:00+00:00"))
    assert updated["ok"]
    completion = service.complete((SCOPE,), task["task_id"], expected_revision=updated["task"]["revision"])
    assert completion["ok"] and completion["next_occurrence"]["due_at"] == "2027-03-15T10:30:00+00:00"


def test_resending_unchanged_clamped_due_does_not_reset_monthly_anchor(task_service):
    service, _, _ = task_service
    task = create(service, "Monthly synthetic task", due_at=datetime.fromisoformat("2027-01-31T10:30:00+00:00"),
                  recurrence="monthly")
    february = service.complete((SCOPE,), task["task_id"], expected_revision=task["revision"])["next_occurrence"]
    assert february["due_at"] == "2027-02-28T10:30:00+00:00"
    edited = service.update((SCOPE,), february["task_id"], expected_revision=february["revision"],
                            title="Renamed", due_at=datetime.fromisoformat(february["due_at"]))
    assert edited["ok"]
    following = service.complete((SCOPE,), february["task_id"], expected_revision=edited["task"]["revision"])
    assert following["ok"] and following["next_occurrence"]["due_at"] == "2027-03-31T10:30:00+00:00"


def test_monthly_recurrence_overflow_is_rejected_before_completion(task_service):
    service, store, events = task_service
    task = create(service, "Far future synthetic task", due_at=datetime.fromisoformat("9999-12-31T10:30:00+00:00"),
                  recurrence="monthly")
    denied = service.complete((SCOPE,), task["task_id"], expected_revision=task["revision"])
    assert not denied["ok"] and store.get(task["task_id"]).state == "open" and len(events) == 1


def test_legacy_monthly_task_does_not_invent_a_missing_anchor(task_service):
    service, store, _ = task_service
    task = create(service, "Legacy synthetic task", due_at=datetime.fromisoformat("2027-02-28T10:30:00+00:00"),
                  recurrence="monthly")
    payload = task_to_dict(store.get(task["task_id"]))
    payload.pop("recurrence_anchor_day")
    legacy = task_from_dict(payload)
    assert legacy.recurrence_anchor_day is None
    store.save(replace(legacy, recurrence_anchor_day=None))
    result = service.complete((SCOPE,), legacy.task_id, expected_revision=legacy.revision)
    assert result["ok"] and result["next_occurrence"]["due_at"] == "2027-03-28T10:30:00+00:00"
    assert result["next_occurrence"]["recurrence_anchor_day"] == 28
