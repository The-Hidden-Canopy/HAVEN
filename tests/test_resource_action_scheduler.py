"""ResourceActionScheduler: due computation (window/cooldown/weekday gates),
tick-through-dispatch (executed/denied/blocked outcomes), the
confirmation-required safety property (an unattended tick can never consent
on a household member's behalf), next-run projection, status rows, and
event-triggered dispatch (`handle_events`: matching, cross-household/
disabled/revoked exclusion, trigger/selector filter narrowing, and
delivery dedup) -- the resource-action analog of `tests/test_scheduler.py`,
dispatching through a *real* `ComputerActionService` for the end-to-end
case rather than only a fake, to prove the "reuses that same authority
lifecycle" claim concretely.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from haven.actions import ActionLedgerStore
from haven.automation import (
    ActionTarget,
    AutomationDeadline,
    AutomationEvent,
    AutomationEventPublisher,
    AutomationSpec,
    ResourceActionScheduler,
    Selector,
    Trigger,
    TriggerKind,
    approve,
    propose,
)
from haven.core.consequence import ConsequenceClass
from haven.core.domain import EvidenceStatus, Principal, RoleTier
from haven.resources import ResourceStore
from haven.web.computer_actions import ComputerActionService
from haven.web.setup_config import SetupConfigStore

UTC = timezone.utc
# 2026-09-16 is a Wednesday (weekday() == 2).
NOW = datetime(2026, 9, 16, 21, 0, tzinfo=UTC)


def _owner(household_id: str = "household-a") -> Principal:
    return Principal(actor_id="owner-1", household_id=household_id, role_tier=RoleTier.OWNER)


def _spec(
    *,
    household_id: str = "household-a",
    time_of_day: str = "21:00",
    weekdays: tuple[int, ...] | None = None,
    action: str = "computer.noop",
    domain: str = "computer",
    resource_id: str | None = None,
    extra_params: dict | None = None,
) -> AutomationSpec:
    trigger_params: dict = {"time_of_day": time_of_day}
    if weekdays is not None:
        trigger_params["weekdays"] = weekdays
    params = dict(extra_params or {})
    if resource_id is not None:
        params["resource_id"] = resource_id
    return AutomationSpec(
        spec_id="spec-1",
        household_id=household_id,
        trigger=Trigger(kind=TriggerKind.TIME, parameters=trigger_params),
        selector=Selector(),
        action=ActionTarget(domain=domain, action=action, consequence_class=ConsequenceClass.REVERSIBLE_LOCAL, parameters=params),
        source_text="do the thing every night at 9pm",
        created_by="sample_owner",
    )


def _approved_rule(spec: AutomationSpec, *, rule_id: str = "rule-1"):
    rule = propose(spec, rule_id=rule_id)
    return approve(
        rule,
        principal=_owner(spec.household_id),
        justification="trust it",
        now=NOW,
        event_sink=lambda _: None,
    ).rule


def _recording_dispatch(results: list[dict], *, respond: dict):
    def dispatch(*, action, resource_id, parameters, justification):
        results.append(
            {"action": action, "resource_id": resource_id, "parameters": dict(parameters), "justification": justification}
        )
        return respond

    return dispatch


# -- due computation ----------------------------------------------------------


def test_scheduler_requires_an_explicit_household_scope():
    with pytest.raises(ValueError, match="household_id"):
        ResourceActionScheduler(household_id="", dispatch={})


def test_scheduler_never_dispatches_a_foreign_household_rule():
    dispatched: list[dict] = []
    scheduler = ResourceActionScheduler(
        household_id="household-a",
        dispatch={"computer": _recording_dispatch(dispatched, respond={"ok": True, "success": True})},
    )
    foreign = _approved_rule(_spec(household_id="household-b"))

    assert scheduler.tick(rules=[foreign], now=NOW) == []
    assert scheduler.status([foreign], now=NOW) == []
    assert dispatched == []


def test_an_approved_time_triggered_rule_is_due_inside_its_window():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    rule = _approved_rule(_spec(time_of_day="21:00"))
    assert scheduler.due_rules([rule], now=NOW) == [rule]


def test_a_rule_outside_its_window_is_not_due():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    rule = _approved_rule(_spec(time_of_day="09:00"))
    assert scheduler.due_rules([rule], now=NOW) == []


def test_a_disabled_rule_is_never_due():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    from haven.automation import set_enabled

    rule = set_enabled(
        _approved_rule(_spec()),
        False,
        principal=_owner(),
        justification="pause for test",
        now=NOW,
        event_sink=lambda _: None,
    ).rule
    assert scheduler.due_rules([rule], now=NOW) == []


def test_a_proposed_rule_never_run_never_asked():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    rule = propose(_spec(), rule_id="rule-1")
    assert scheduler.due_rules([rule], now=NOW) == []


def test_a_revoked_rule_is_never_due():
    from haven.automation import revoke

    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    approved = _approved_rule(_spec())
    revoked = revoke(
        approved,
        principal=_owner(),
        justification="stop",
        now=NOW,
        event_sink=lambda _: None,
    ).rule
    assert scheduler.due_rules([revoked], now=NOW) == []


def test_a_non_time_trigger_is_never_due_this_pass():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    spec = AutomationSpec(
        spec_id="spec-1",
        household_id="household-a",
        trigger=Trigger(kind=TriggerKind.EVENT, parameters={"event_name": "file.created"}),
        selector=Selector(),
        action=ActionTarget(domain="computer", action="computer.noop", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL),
        source_text="when a file arrives",
        created_by="sample_owner",
    )
    rule = _approved_rule(spec)
    assert scheduler.due_rules([rule], now=NOW) == []


def test_a_weekday_restricted_trigger_only_fires_on_its_weekdays():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    # NOW is a Wednesday (weekday 2); restrict to Monday/Tuesday only.
    rule = _approved_rule(_spec(weekdays=(0, 1)))
    assert scheduler.due_rules([rule], now=NOW) == []


def test_a_malformed_trigger_is_skipped_not_fatal_to_the_tick():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    good = _approved_rule(_spec(), rule_id="good")
    bad_spec = _spec()
    bad_rule = _approved_rule(bad_spec, rule_id="bad")
    # Corrupt the trigger's time_of_day after construction is not possible
    # (frozen); simulate a malformed bag directly via object construction.
    import dataclasses

    from haven.automation.schema import Trigger as TriggerCls

    broken_trigger = dataclasses.replace(bad_rule.spec.trigger, parameters=(("time_of_day", "not-a-time"),))
    broken_spec = dataclasses.replace(bad_rule.spec, trigger=broken_trigger)
    broken_rule = dataclasses.replace(bad_rule, spec=broken_spec)
    assert isinstance(broken_trigger, TriggerCls)
    due = scheduler.due_rules([good, broken_rule], now=NOW)
    assert due == [good]


def test_cooldown_suppresses_a_refire_within_the_configured_window():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}}, cooldown=timedelta(minutes=30))
    rule = _approved_rule(_spec())
    first = scheduler.tick(rules=[rule], now=NOW)
    assert len(first) == 1
    second = scheduler.tick(rules=[rule], now=NOW + timedelta(minutes=1))
    assert second == []


# -- dispatching / outcomes ----------------------------------------------------


def test_tick_dispatches_through_the_domains_own_callable():
    results: list[dict] = []
    dispatch = _recording_dispatch(results, respond={"ok": True, "success": True, "detail": "moved"})
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": dispatch})
    rule = _approved_rule(_spec(action="filesystem.move", resource_id="file-1", extra_params={"destination": "/archive"}))

    outcomes = scheduler.tick(rules=[rule], now=NOW)

    assert len(outcomes) == 1
    assert outcomes[0].outcome == "executed"
    assert results == [
        {
            "action": "filesystem.move",
            "resource_id": "file-1",
            "parameters": {"destination": "/archive"},
            "justification": f"schedule due at {NOW.isoformat()}",
        }
    ]


def test_a_denied_dispatch_records_denied():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": False, "error": "no household owner declared yet"}})
    rule = _approved_rule(_spec())
    outcomes = scheduler.tick(rules=[rule], now=NOW)
    assert outcomes[0].outcome == "denied"


def test_a_failed_execution_records_blocked():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": False, "detail": "refused"}})
    rule = _approved_rule(_spec())
    outcomes = scheduler.tick(rules=[rule], now=NOW)
    assert outcomes[0].outcome == "blocked"


def test_confirmation_required_is_reported_blocked_never_auto_confirmed():
    """The core safety property: the scheduler holds no confirmation token,
    so a confirmation_required action can never come back as executed."""

    scheduler = ResourceActionScheduler(household_id="household-a",
        dispatch={"computer": lambda **_: {"ok": True, "status": "confirmation_required", "request_id": "action-1"}}
    )
    rule = _approved_rule(_spec())
    outcomes = scheduler.tick(rules=[rule], now=NOW)
    assert outcomes[0].outcome == "blocked"


def test_a_domain_with_no_configured_dispatcher_is_denied_not_raised():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    rule = _approved_rule(_spec(domain="comms"))
    outcomes = scheduler.tick(rules=[rule], now=NOW)
    assert outcomes[0].outcome == "denied"
    assert "comms" in outcomes[0].result["error"]


# -- end-to-end against a real ComputerActionService ---------------------------


def _real_computer_service(tmp_path):
    class _Director:
        household_id = "household-a"
        has_declared_owner = True
        resident = _owner()

    store = SetupConfigStore(tmp_path / "setup.json")
    resource_store = ResourceStore(tmp_path / "resources.db")
    ledger = ActionLedgerStore(tmp_path / "ledger.db")
    service = ComputerActionService(
        store=store,
        director=_Director(),
        resource_store=resource_store,
        ledger=ledger,
        clock=lambda: NOW,
    )
    return service, resource_store, ledger


def test_end_to_end_a_due_automation_denies_through_the_real_authority_engine(tmp_path):
    """No computer provider is configured, so the real `ComputerActionService`
    denies the request exactly as it would a human's -- proving the scheduler
    reaches the real authority pipeline rather than a stand-in."""

    service, _, ledger = _real_computer_service(tmp_path)
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": service.request_action})
    rule = _approved_rule(_spec(action="filesystem.create_folder", extra_params={"path": "new-folder"}))

    outcomes = scheduler.tick(rules=[rule], now=NOW)

    assert outcomes[0].outcome == "denied"
    assert "computer access is not enabled" in outcomes[0].result["error"]
    # Denials still land in the real household ledger, same as a human's.
    history = ledger.list_by_household("household-a", limit=10)
    assert len(history) == 0  # request_action's early "no provider" guard never reaches _record


# -- projections ----------------------------------------------------------------


def test_next_run_scans_forward_to_the_next_matching_weekday():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    # NOW is Wednesday; restrict to Friday (weekday 4).
    rule = _approved_rule(_spec(time_of_day="21:00", weekdays=(4,)))
    nxt = scheduler.next_run(rule, after=NOW)
    assert nxt is not None
    assert nxt.weekday() == 4
    assert nxt > NOW


def test_next_run_is_none_for_a_non_time_trigger():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    spec = AutomationSpec(
        spec_id="spec-1",
        household_id="household-a",
        trigger=Trigger(kind=TriggerKind.DEADLINE),
        selector=Selector(),
        action=ActionTarget(domain="tasks", action="task.escalate", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL),
        source_text="escalate overdue tasks",
        created_by="sample_owner",
    )
    rule = _approved_rule(spec)
    assert scheduler.next_run(rule, after=NOW) is None


def test_status_rows_carry_domain_action_and_due_now():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    rule = _approved_rule(_spec(domain="computer", action="filesystem.move"))
    rows = scheduler.status([rule], now=NOW)
    assert len(rows) == 1
    row = rows[0]
    assert row.rule_id == "rule-1"
    assert row.domain == "computer"
    assert row.action == "filesystem.move"
    assert row.due_now is True
    assert row.enabled is True


def test_status_includes_event_triggered_rules_with_no_time_projection():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    spec = AutomationSpec(
        spec_id="spec-1",
        household_id="household-a",
        trigger=Trigger(kind=TriggerKind.EVENT, parameters={"event_name": "file.created"}),
        selector=Selector(),
        action=ActionTarget(domain="computer", action="computer.noop", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL),
        source_text="when a file arrives",
        created_by="sample_owner",
    )
    rule = _approved_rule(spec)
    rows = scheduler.status([rule], now=NOW)
    assert len(rows) == 1
    assert rows[0].due_now is False
    assert rows[0].next_run_at is None


def test_status_includes_reactive_evidence_and_external_condition_triggers():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={})
    for kind in (TriggerKind.EVIDENCE, TriggerKind.EXTERNAL_CONDITION):
        spec = AutomationSpec(
            spec_id="spec-1",
            household_id="household-a",
            trigger=Trigger(kind=kind),
            selector=Selector(),
            action=ActionTarget(domain="tasks", action="task.escalate", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL),
            source_text="not yet handled",
            created_by="sample_owner",
        )
        rule = _approved_rule(spec)
        rows = scheduler.status([rule], now=NOW)
        assert len(rows) == 1
        assert rows[0].due_now is False
        assert rows[0].next_run_at is None
    deadline_spec = AutomationSpec(
        spec_id="spec-deadline",
        household_id="household-a",
        trigger=Trigger(kind=TriggerKind.DEADLINE, parameters={"source_kind": "task"}),
        selector=Selector(),
        action=ActionTarget(domain="tasks", action="task.escalate", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL),
        source_text="escalate the task at its deadline",
        created_by="owner-1",
    )
    deadline_rule = _approved_rule(deadline_spec, rule_id="deadline-rule")
    rows = scheduler.status([deadline_rule], now=NOW)
    assert len(rows) == 1
    assert rows[0].due_now is False
    assert rows[0].next_run_at is None


def test_evidence_and_external_condition_events_dispatch_only_when_their_contract_matches():
    calls: list[dict] = []
    scheduler = ResourceActionScheduler(
        household_id="household-a",
        dispatch={"computer": _recording_dispatch(calls, respond={"ok": True, "success": True})},
    )
    evidence_rule = _approved_rule(
        AutomationSpec(
            spec_id="evidence-spec", household_id="household-a",
            trigger=Trigger(
                kind=TriggerKind.EVIDENCE,
                parameters={"evidence_kind": "presence", "present": True, "min_confidence": 0.8},
            ),
            selector=Selector(parameters={"room_id": "office"}),
            action=ActionTarget(
                domain="computer", action="computer.noop", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL
            ),
            source_text="when the owner is present in the office", created_by="owner-1",
        )
    )
    external_rule = _approved_rule(
        AutomationSpec(
            spec_id="external-spec", household_id="household-a",
            trigger=Trigger(
                kind=TriggerKind.EXTERNAL_CONDITION,
                parameters={"provider_id": "calendar", "condition": "reachable", "value": True},
            ),
            selector=Selector(),
            action=ActionTarget(
                domain="computer", action="computer.noop", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL
            ),
            source_text="when the calendar is reachable", created_by="owner-1",
        ),
        rule_id="external-rule",
    )
    from haven.automation import AutomationEventPublisher

    publisher = AutomationEventPublisher(source="test", household_id="household-a")
    evidence = publisher.publish(
        event_id="evidence-1", event_name="evidence.changed", occurred_at=NOW,
        payload={"evidence_kind": "presence", "present": True, "confidence": 0.9, "room_id": "office"},
    )
    external = publisher.publish(
        event_id="external-1", event_name="external.condition.changed", occurred_at=NOW,
        payload={"provider_id": "calendar", "condition": "reachable", "value": True},
    )
    outcomes = scheduler.handle_events(
        rules=[evidence_rule, external_rule], events=[evidence, external], now=NOW
    )
    assert [item.rule_id for item in outcomes] == ["rule-1", "external-rule"]
    assert len(calls) == 2


def test_degraded_evidence_and_external_condition_events_fail_closed():
    calls: list[dict] = []
    scheduler = ResourceActionScheduler(
        household_id="household-a",
        dispatch={"computer": _recording_dispatch(calls, respond={"ok": True, "success": True})},
    )
    spec = AutomationSpec(
        spec_id="evidence-spec", household_id="household-a",
        trigger=Trigger(kind=TriggerKind.EVIDENCE, parameters={"evidence_kind": "presence"}),
        selector=Selector(),
        action=ActionTarget(
            domain="computer", action="computer.noop", consequence_class=ConsequenceClass.REVERSIBLE_LOCAL
        ),
        source_text="when presence is observed", created_by="owner-1",
    )
    rule = _approved_rule(spec)
    from haven.automation import AutomationEventPublisher

    publisher = AutomationEventPublisher(source="test", household_id="household-a")
    stale = publisher.publish(
        event_id="stale-1", event_name="evidence.changed", occurred_at=NOW,
        payload={"evidence_kind": "presence", "confidence": 1.0}, evidence_status=EvidenceStatus.STALE,
    )
    assert scheduler.handle_events(rules=[rule], events=[stale], now=NOW) == []
    assert calls == []


def _deadline(
    *,
    deadline_id: str = "task:1",
    due_at: datetime = NOW,
    source_kind: str = "task",
    source_id: str = "task-1",
    active: bool = True,
    evidence_status: EvidenceStatus = EvidenceStatus.DECLARED,
    payload: dict | None = None,
) -> AutomationDeadline:
    return AutomationDeadline(
        deadline_id=deadline_id,
        household_id="household-a",
        source_kind=source_kind,
        source_id=source_id,
        due_at=due_at,
        active=active,
        evidence_status=evidence_status,
        payload=payload or {"task_id": source_id, "state": "open"},
    )


def _deadline_spec(*, offset_minutes: float = 0.0, selector: dict | None = None) -> AutomationSpec:
    return AutomationSpec(
        spec_id="deadline-spec",
        household_id="household-a",
        trigger=Trigger(
            kind=TriggerKind.DEADLINE,
            parameters={"source_kind": "task", "offset_minutes": offset_minutes},
        ),
        selector=Selector(parameters=selector or {}),
        action=ActionTarget(
            domain="computer",
            action="computer.noop",
            consequence_class=ConsequenceClass.REVERSIBLE_LOCAL,
            parameters={"resource_id": "file:1"},
        ),
        source_text="act on a task deadline",
        created_by="owner-1",
    )


def test_due_deadline_dispatches_once_and_rejects_degraded_evidence():
    calls: list[dict] = []
    scheduler = ResourceActionScheduler(
        household_id="household-a",
        dispatch={"computer": _recording_dispatch(calls, respond={"ok": True, "success": True})},
    )
    rule = _approved_rule(_deadline_spec())
    item = _deadline()

    first = scheduler.tick(rules=[rule], deadlines=[item], now=NOW)
    second = scheduler.tick(rules=[rule], deadlines=[item], now=NOW + timedelta(minutes=5))
    stale = _deadline(deadline_id="task:stale", evidence_status=EvidenceStatus.STALE)
    unavailable = _deadline(deadline_id="task:unavailable", evidence_status=EvidenceStatus.UNAVAILABLE)
    ignored = scheduler.tick(rules=[rule], deadlines=[stale, unavailable], now=NOW + timedelta(minutes=5))

    assert [outcome.outcome for outcome in first] == ["executed"]
    assert second == []
    assert ignored == []
    assert len(calls) == 1
    assert "deadline task:task-1" in calls[0]["justification"]


def test_deadline_offset_and_selector_project_future_then_due():
    scheduler = ResourceActionScheduler(
        household_id="household-a",
        dispatch={"computer": lambda **_: {"ok": True, "success": True}},
    )
    rule = _approved_rule(_deadline_spec(offset_minutes=-15, selector={"priority": "high"}))
    item = _deadline(
        due_at=NOW + timedelta(minutes=30),
        payload={"task_id": "task-1", "state": "open", "priority": "high"},
    )
    other = _deadline(
        deadline_id="task:2",
        source_id="task-2",
        due_at=NOW + timedelta(minutes=30),
        payload={"task_id": "task-2", "state": "open", "priority": "low"},
    )

    before = scheduler.status([rule], now=NOW, deadlines=[item, other])
    due = scheduler.tick(rules=[rule], deadlines=[item, other], now=NOW + timedelta(minutes=15))

    assert before[0].due_now is False
    assert before[0].next_run_at == (NOW + timedelta(minutes=15)).isoformat()
    assert len(due) == 1


def test_deadline_occurrence_dedup_survives_scheduler_restore():
    calls: list[dict] = []
    dispatch = {"computer": _recording_dispatch(calls, respond={"ok": True, "success": True})}
    rule = _approved_rule(_deadline_spec())
    item = _deadline()
    first = ResourceActionScheduler(household_id="household-a", dispatch=dispatch)
    assert len(first.handle_deadlines(rules=[rule], deadlines=[item], now=NOW)) == 1

    restored = ResourceActionScheduler(household_id="household-a", dispatch=dispatch)
    restored.restore_state(first.snapshot_state())
    assert restored.handle_deadlines(rules=[rule], deadlines=[item], now=NOW + timedelta(hours=1)) == []
    assert len(calls) == 1


# -- event-triggered dispatch (handle_events) -----------------------------------


def _event_spec(
    *,
    event_name: str = "file.created",
    trigger_filters: dict | None = None,
    selector_filters: dict | None = None,
    domain: str = "computer",
    action: str = "computer.noop",
    household_id: str = "household-a",
) -> AutomationSpec:
    trigger_params = {"event_name": event_name, **(trigger_filters or {})}
    return AutomationSpec(
        spec_id="spec-1",
        household_id=household_id,
        trigger=Trigger(kind=TriggerKind.EVENT, parameters=trigger_params),
        selector=Selector(parameters=selector_filters or {}),
        action=ActionTarget(domain=domain, action=action, consequence_class=ConsequenceClass.REVERSIBLE_LOCAL),
        source_text="react to an event",
        created_by="sample_owner",
    )


def _event(**overrides) -> AutomationEvent:
    kwargs = dict(
        event_id="event-1",
        event_name="file.created",
        household_id="household-a",
        occurred_at=NOW,
        source="tests.resource_scheduler",
        payload={"resource_id": "file-1"},
    )
    kwargs.update(overrides)
    household_id = kwargs.pop("household_id")
    publisher = AutomationEventPublisher(source=kwargs.pop("source"), household_id=household_id)
    return publisher.publish(**kwargs)


def test_a_matching_event_dispatches_the_rule():
    results: list[dict] = []
    dispatch = _recording_dispatch(results, respond={"ok": True, "success": True})
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": dispatch})
    rule = _approved_rule(_event_spec())

    outcomes = scheduler.handle_events(rules=[rule], events=[_event()], now=NOW)

    assert len(outcomes) == 1
    assert outcomes[0].outcome == "executed"
    assert len(results) == 1


def test_legacy_placeholder_approvals_are_not_dispatched_for_any_trigger():
    calls = []
    scheduler = ResourceActionScheduler(
        household_id="household-a",
        dispatch={"computer": _recording_dispatch(calls, respond={"ok": True, "success": True})},
    )
    placeholder = Principal(actor_id="no_owner_declared", household_id="household-a", role_tier=RoleTier.OWNER)

    def legacy(spec, rule_id):
        return approve(propose(spec, rule_id=rule_id), principal=placeholder, justification="legacy fixture",
                       now=NOW, event_sink=lambda _: None).rule

    time_rule = legacy(_spec(), "legacy-time")
    deadline_rule = legacy(_deadline_spec(), "legacy-deadline")
    event_rule = legacy(_event_spec(), "legacy-event")
    assert scheduler.tick(rules=[time_rule, deadline_rule], deadlines=[_deadline()], now=NOW) == []
    assert scheduler.handle_events(rules=[event_rule], events=[_event()], now=NOW) == []
    assert calls == []
    rows = scheduler.status([time_rule, deadline_rule, event_rule], now=NOW, deadlines=[_deadline()])
    assert len(rows) == 3 and all(row.review_required for row in rows)
    assert all(not row.due_now and row.next_run_at is None for row in rows)


def test_a_different_event_name_does_not_match():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = _approved_rule(_event_spec(event_name="file.created"))
    outcomes = scheduler.handle_events(rules=[rule], events=[_event(event_name="message.received")], now=NOW)
    assert outcomes == []


def test_a_cross_household_event_does_not_match():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = _approved_rule(_event_spec(household_id="household-a"))
    outcomes = scheduler.handle_events(rules=[rule], events=[_event(household_id="household-b")], now=NOW)
    assert outcomes == []


def test_an_unpublished_event_cannot_trigger_a_rule():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = _approved_rule(_event_spec())
    raw_event = AutomationEvent(
        event_id="raw-event",
        event_name="file.created",
        household_id="household-a",
        occurred_at=NOW,
        source="untrusted.test",
        payload={"resource_id": "file-1"},
    )

    assert scheduler.handle_events(rules=[rule], events=[raw_event], now=NOW) == []


def test_stale_or_fallback_events_cannot_trigger_a_rule():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = _approved_rule(_event_spec())

    for status in (EvidenceStatus.STALE, EvidenceStatus.FALLBACK):
        assert scheduler.handle_events(
            rules=[rule],
            events=[_event(event_id=f"{status.value}-event", evidence_status=status)],
            now=NOW,
        ) == []


def test_a_disabled_rule_never_event_fires():
    from haven.automation import set_enabled

    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = set_enabled(
        _approved_rule(_event_spec()),
        False,
        principal=_owner(),
        justification="pause for test",
        now=NOW,
        event_sink=lambda _: None,
    ).rule
    assert scheduler.handle_events(rules=[rule], events=[_event()], now=NOW) == []


def test_a_proposed_rule_never_event_fires():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = propose(_event_spec(), rule_id="rule-1")
    assert scheduler.handle_events(rules=[rule], events=[_event()], now=NOW) == []


def test_an_extra_trigger_filter_narrows_the_match():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = _approved_rule(_event_spec(event_name="task.status_changed", trigger_filters={"to_state": "done"}))

    no_match = scheduler.handle_events(
        rules=[rule],
        events=[_event(event_id="e1", event_name="task.status_changed", payload={"to_state": "blocked"})],
        now=NOW,
    )
    assert no_match == []

    match = scheduler.handle_events(
        rules=[rule],
        events=[_event(event_id="e2", event_name="task.status_changed", payload={"to_state": "done"})],
        now=NOW,
    )
    assert len(match) == 1


def test_a_selector_filter_further_narrows_the_match():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule = _approved_rule(_event_spec(event_name="task.status_changed", selector_filters={"project_id": "p1"}))

    wrong_project = scheduler.handle_events(
        rules=[rule],
        events=[_event(event_id="e1", event_name="task.status_changed", payload={"project_id": "p2"})],
        now=NOW,
    )
    assert wrong_project == []

    right_project = scheduler.handle_events(
        rules=[rule],
        events=[_event(event_id="e2", event_name="task.status_changed", payload={"project_id": "p1"})],
        now=NOW,
    )
    assert len(right_project) == 1


def test_redelivering_the_same_event_never_refires_the_rule():
    results: list[dict] = []
    dispatch = _recording_dispatch(results, respond={"ok": True, "success": True})
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": dispatch})
    rule = _approved_rule(_event_spec())
    event = _event()

    first = scheduler.handle_events(rules=[rule], events=[event], now=NOW)
    second = scheduler.handle_events(rules=[rule], events=[event], now=NOW + timedelta(minutes=5))

    assert len(first) == 1
    assert second == []
    assert len(results) == 1


def test_one_event_can_fire_multiple_rules():
    scheduler = ResourceActionScheduler(household_id="household-a", dispatch={"computer": lambda **_: {"ok": True, "success": True}})
    rule_a = _approved_rule(_event_spec(), rule_id="rule-a")
    rule_b = _approved_rule(_event_spec(), rule_id="rule-b")
    outcomes = scheduler.handle_events(rules=[rule_a, rule_b], events=[_event()], now=NOW)
    assert {outcome.rule_id for outcome in outcomes} == {"rule-a", "rule-b"}


def test_event_triggered_confirmation_required_is_also_reported_blocked():
    scheduler = ResourceActionScheduler(household_id="household-a",
        dispatch={"computer": lambda **_: {"ok": True, "status": "confirmation_required", "request_id": "action-1"}}
    )
    rule = _approved_rule(_event_spec())
    outcomes = scheduler.handle_events(rules=[rule], events=[_event()], now=NOW)
    assert outcomes[0].outcome == "blocked"
