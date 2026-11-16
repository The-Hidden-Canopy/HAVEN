from datetime import datetime, timezone

import pytest

from haven.core.consequence import ConsequenceClass
from haven.core.domain import Principal, RoleTier
from haven.goals import (
    GoalCheckpoint,
    GoalService,
    GoalServiceError,
    GoalState,
    GoalStepRecord,
    GoalStore,
    RunOutcome,
    StepState,
)


NOW = datetime(2026, 10, 14, 12, 0, tzinfo=timezone.utc)
SCOPE = "scope:visible"


def _principal(actor="principal:owner", role=RoleTier.OWNER, household="household:test"):
    return Principal(actor_id=actor, household_id=household, role_tier=role)


def _step(step_id="step:one", *, depends_on=(), approval=True):
    return GoalStepRecord(
        step_id=step_id,
        scope_id=SCOPE,
        kind="task.create",
        operation_ref="task.create",
        source_refs=("project:source",),
        depends_on=depends_on,
        consequence_class=ConsequenceClass.REVERSIBLE_LOCAL,
        required_human_approval=approval,
    )


def _service(tmp_path, *, visible=(SCOPE,), clock=lambda: NOW):
    store = GoalStore(tmp_path / "goals.db")
    service = GoalService(store=store, visible_scope_ids=lambda _principal: tuple(visible), clock=clock)
    return service, store


def _goal(service):
    return service.create(
        principal=_principal(),
        goal_id="goal:proposal",
        scope_id=SCOPE,
        objective="Finish the proposal",
        steps=(_step(),),
    )


def test_goal_lifecycle_is_durable_and_audited(tmp_path):
    service, store = _service(tmp_path)
    created = _goal(service)
    active = service.transition(
        created.goal_id,
        principal=_principal(),
        expected_revision=created.revision,
        next_state=GoalState.ACTIVE,
        justification="start the approved work",
    )
    assert store.get(created.goal_id).status is GoalState.ACTIVE
    assert [event.event_type for event in store.events(created.goal_id)] == ["goal.created", "goal.transition"]
    assert active.revision == created.revision + 1


def test_wrong_role_and_cross_scope_are_denied_without_events(tmp_path):
    service, store = _service(tmp_path)
    created = _goal(service)
    with pytest.raises(GoalServiceError) as role_error:
        service.transition(
            created.goal_id,
            principal=_principal(actor="principal:guest", role=RoleTier.GUEST),
            expected_revision=created.revision,
            next_state=GoalState.ACTIVE,
            justification="should not work",
        )
    assert role_error.value.code == "wrong_role_tier"
    other_service = GoalService(
        store=store,
        visible_scope_ids=lambda _principal: ("scope:other",),
        clock=lambda: NOW,
    )
    with pytest.raises(GoalServiceError) as scope_error:
        other_service.get(created.goal_id, _principal())
    assert scope_error.value.code == "out_of_scope"
    assert len(store.events(created.goal_id)) == 1


def test_invalid_transition_and_missing_justification_are_blocked(tmp_path):
    service, store = _service(tmp_path)
    created = _goal(service)
    with pytest.raises(GoalServiceError) as invalid:
        service.transition(
            created.goal_id,
            principal=_principal(),
            expected_revision=created.revision,
            next_state=GoalState.COMPLETED,
            justification="skip",
        )
    assert invalid.value.code == "invalid_state_transition"
    with pytest.raises(GoalServiceError) as missing:
        service.transition(
            created.goal_id,
            principal=_principal(),
            expected_revision=created.revision,
            next_state=GoalState.CANCELLED,
            justification=" ",
        )
    assert missing.value.code == "missing_justification"
    assert len(store.events(created.goal_id)) == 1


def test_dispatch_intent_is_idempotent_and_unknown_outcome_never_becomes_verified(tmp_path):
    service, store = _service(tmp_path)
    created = _goal(service)
    active = service.transition(
        created.goal_id,
        principal=_principal(),
        expected_revision=created.revision,
        next_state=GoalState.ACTIVE,
        justification="start",
    )
    run, running, first = service.begin_step(
        created.goal_id,
        step_id="step:one",
        principal=_principal(),
        expected_revision=active.revision,
        idempotency_key="goal:proposal/step:one/v1",
        human_confirmed=True,
    )
    replay, replay_goal, second = service.begin_step(
        created.goal_id,
        step_id="step:one",
        principal=_principal(),
        expected_revision=active.revision,
        idempotency_key="goal:proposal/step:one/v1",
        human_confirmed=True,
    )
    assert first is True and second is False
    assert replay.run_id == run.run_id and replay_goal.revision == running.revision
    finished, reconciled = service.finish_step(
        run.run_id,
        principal=_principal(),
        outcome=RunOutcome.UNKNOWN_OUTCOME,
        safe_reason="the provider connection closed after dispatch; lookup is required",
    )
    assert finished.reconciliation_required is True
    assert reconciled.status is GoalState.RECONCILE
    assert reconciled.steps[0].state is StepState.UNKNOWN_OUTCOME
    assert len(store.runs(created.goal_id)) == 1


def test_unknown_outcome_requires_reason_and_restart_preserves_it(tmp_path):
    service, _ = _service(tmp_path)
    created = _goal(service)
    active = service.transition(
        created.goal_id,
        principal=_principal(),
        expected_revision=created.revision,
        next_state=GoalState.ACTIVE,
        justification="start",
    )
    run, _, _ = service.begin_step(
        created.goal_id,
        step_id="step:one",
        principal=_principal(),
        expected_revision=active.revision,
        idempotency_key="goal:proposal/step:one/v1",
        human_confirmed=True,
    )
    with pytest.raises(GoalServiceError) as error:
        service.finish_step(run.run_id, principal=_principal(), outcome=RunOutcome.UNKNOWN_OUTCOME)
    assert error.value.code == "missing_reconciliation_reason"
    reopened = GoalStore(tmp_path / "goals.db")
    assert reopened.runs(created.goal_id)[0].state is RunOutcome.DISPATCH_INTENDED


def test_checkpoint_requires_current_revision_and_preserves_unresolved_items(tmp_path):
    service, store = _service(tmp_path)
    created = _goal(service)
    checkpoint = GoalCheckpoint(
        goal_id=created.goal_id,
        source_revisions=(("project:source", 4),),
        unresolved=("calendar unavailable",),
        runnable_frontier=("step:one",),
        reconciliation_watermark=None,
        updated_at=NOW,
    )
    saved, updated = service.save_checkpoint(
        checkpoint,
        principal=_principal(),
        expected_revision=created.revision,
    )
    assert saved.unresolved == ("calendar unavailable",)
    assert store.checkpoint(created.goal_id) == checkpoint
    assert updated.revision == created.revision + 1


def test_store_cannot_bypass_transition_map_or_append_foreign_event(tmp_path):
    service, store = _service(tmp_path)
    created = _goal(service)
    with pytest.raises(ValueError, match="invalid goal transition"):
        store.execute_transition(
            created.goal_id,
            actor_id="principal:owner",
            scope_id=SCOPE,
            expected_revision=created.revision,
            next_state=GoalState.COMPLETED,
            reason="bypass attempt",
            occurred_at=NOW,
            correlation_id="corr:bypass",
        )
    with pytest.raises(ValueError, match="scope"):
        store.append_domain_event(
            store.events(created.goal_id)[0].__class__(
                event_id="goal-event:foreign",
                goal_id=created.goal_id,
                scope_id="scope:hidden",
                actor_id="principal:owner",
                event_type="goal.fake",
                occurred_at=NOW,
                from_state=None,
                to_state="draft",
                reason="foreign scope",
                correlation_id="corr:foreign",
            )
        )
