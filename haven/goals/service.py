"""Governed lifecycle operations for durable goals."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from typing import Callable
from uuid import uuid4

from haven.core.domain import Principal, RoleTier
from haven.core.time import require_aware_utc

from .contracts import (
    GoalCheckpoint,
    GoalRecord,
    GoalState,
    GoalStepRecord,
    GoalRunRecord,
    GOAL_TRANSITIONS,
    RunOutcome,
    StepState,
)
from .store import GoalStore


class GoalServiceError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class GoalService:
    """Own goal policy; delegate durable state and audit to ``GoalStore``."""

    def __init__(
        self,
        *,
        store: GoalStore,
        visible_scope_ids: Callable[[Principal], tuple[str, ...]],
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._store = store
        self._visible_scope_ids = visible_scope_ids
        self._clock = clock or _now

    def create(
        self,
        *,
        principal: Principal,
        goal_id: str,
        scope_id: str,
        objective: str,
        steps: tuple[GoalStepRecord, ...] | list[GoalStepRecord],
        deadline_at: datetime | None = None,
        plan_id: str | None = None,
        origin: str = "user",
        correlation_id: str | None = None,
    ) -> GoalRecord:
        self._require_actor(principal, scope_id)
        normalized_steps = tuple(steps)
        self._validate_steps(normalized_steps, scope_id)
        now = require_aware_utc(self._clock(), name="goal time")
        if deadline_at is not None:
            deadline_at = require_aware_utc(deadline_at, name="deadline_at")
        goal = GoalRecord(
            goal_id=goal_id,
            principal_id=principal.actor_id,
            scope_id=scope_id,
            objective=objective,
            status=GoalState.DRAFT,
            created_at=now,
            updated_at=now,
            steps=normalized_steps,
            deadline_at=deadline_at,
            origin=origin,
            plan_id=plan_id,
        )
        try:
            return self._store.create(
                goal,
                actor_id=principal.actor_id,
                reason="goal created by authorized principal",
                occurred_at=now,
                correlation_id=correlation_id or f"goal-create:{uuid4()}",
            )
        except ValueError as exc:
            raise GoalServiceError("goal_create_rejected", str(exc)) from exc

    def transition(
        self,
        goal_id: str,
        *,
        principal: Principal,
        expected_revision: int,
        next_state: GoalState,
        justification: str,
        correlation_id: str | None = None,
    ) -> GoalRecord:
        goal = self._authorized_goal(goal_id, principal)
        if next_state not in GOAL_TRANSITIONS[goal.status]:
            raise GoalServiceError(
                "invalid_state_transition",
                f"{goal.status.value} cannot transition to {next_state.value}",
            )
        if next_state in {GoalState.PAUSED, GoalState.CANCELLED} and not justification.strip():
            raise GoalServiceError("missing_justification", "pausing or cancelling a goal requires a justification")
        try:
            return self._store.execute_transition(
                goal.goal_id,
                actor_id=principal.actor_id,
                scope_id=goal.scope_id,
                expected_revision=expected_revision,
                next_state=next_state,
                reason=justification.strip() or f"goal transitioned to {next_state.value}",
                occurred_at=require_aware_utc(self._clock(), name="goal time"),
                correlation_id=correlation_id or f"goal-transition:{uuid4()}",
            )
        except ValueError as exc:
            raise GoalServiceError("goal_transition_rejected", str(exc)) from exc

    def begin_step(
        self,
        goal_id: str,
        *,
        step_id: str,
        principal: Principal,
        expected_revision: int,
        idempotency_key: str,
        human_confirmed: bool = False,
        correlation_id: str | None = None,
    ) -> tuple[GoalRunRecord, GoalRecord, bool]:
        goal = self._authorized_goal(goal_id, principal)
        existing = self._store.run_by_idempotency(idempotency_key)
        if existing is not None:
            if existing.goal_id != goal_id or existing.step_id != step_id:
                raise GoalServiceError("idempotency_mismatch", "idempotency key belongs to a different goal step")
            return existing, goal, False
        step = next((step for step in goal.steps if step.step_id == step_id), None)
        if step is None:
            raise GoalServiceError("unknown_step", f"unknown goal step: {step_id}")
        if step.required_human_approval and not human_confirmed:
            raise GoalServiceError("approval_required", "the exact goal step still requires human confirmation")
        if goal.status not in {GoalState.ACTIVE, GoalState.READY_FOR_REVIEW, GoalState.NEXT_STEP}:
            raise GoalServiceError("goal_not_runnable", f"goal is {goal.status.value}")
        if any(
            dependency.state is not StepState.VERIFIED
            for dependency in goal.steps
            if dependency.step_id in step.depends_on
        ):
            raise GoalServiceError("dependency_blocked", "all goal step dependencies must be verified")
        try:
            return self._store.begin_run(
                goal_id=goal_id,
                step_id=step_id,
                actor_id=principal.actor_id,
                scope_id=goal.scope_id,
                expected_revision=expected_revision,
                idempotency_key=idempotency_key,
                occurred_at=require_aware_utc(self._clock(), name="goal time"),
                correlation_id=correlation_id or f"goal-run:{uuid4()}",
            )
        except ValueError as exc:
            raise GoalServiceError("goal_dispatch_intent_rejected", str(exc)) from exc

    def finish_step(
        self,
        run_id: str,
        *,
        principal: Principal,
        outcome: RunOutcome,
        receipt_id: str | None = None,
        safe_reason: str = "",
        correlation_id: str | None = None,
    ) -> tuple[GoalRunRecord, GoalRecord]:
        runs = [run for goal in self._store.list_visible(self._visible_scope_ids(principal)) for run in self._store.runs(goal.goal_id) if run.run_id == run_id]
        if not runs:
            raise GoalServiceError("unknown_run", f"unknown goal run: {run_id}")
        run = runs[0]
        goal = self._authorized_goal(run.goal_id, principal)
        if outcome is RunOutcome.UNKNOWN_OUTCOME and not safe_reason.strip():
            raise GoalServiceError("missing_reconciliation_reason", "unknown outcome requires a safe reason")
        try:
            return self._store.finish_run(
                run_id=run_id,
                actor_id=principal.actor_id,
                scope_id=goal.scope_id,
                outcome=outcome,
                occurred_at=require_aware_utc(self._clock(), name="goal time"),
                correlation_id=correlation_id or f"goal-finish:{uuid4()}",
                receipt_id=receipt_id,
                safe_reason=safe_reason,
            )
        except ValueError as exc:
            raise GoalServiceError("goal_outcome_rejected", str(exc)) from exc

    def save_checkpoint(
        self,
        checkpoint: GoalCheckpoint,
        *,
        principal: Principal,
        expected_revision: int,
        correlation_id: str | None = None,
    ) -> tuple[GoalCheckpoint, GoalRecord]:
        goal = self._authorized_goal(checkpoint.goal_id, principal)
        if checkpoint.goal_id != goal.goal_id:
            raise GoalServiceError("goal_mismatch", "checkpoint does not identify the authorized goal")
        try:
            return self._store.save_checkpoint(
                checkpoint,
                actor_id=principal.actor_id,
                scope_id=goal.scope_id,
                expected_revision=expected_revision,
                correlation_id=correlation_id or f"goal-checkpoint:{uuid4()}",
            )
        except ValueError as exc:
            raise GoalServiceError("checkpoint_rejected", str(exc)) from exc

    def list(self, principal: Principal) -> tuple[GoalRecord, ...]:
        self._require_principal(principal)
        return self._store.list_visible(self._visible_scope_ids(principal))

    def get(self, goal_id: str, principal: Principal) -> GoalRecord:
        return self._authorized_goal(goal_id, principal)

    def runnable_frontier(self, goal: GoalRecord) -> tuple[str, ...]:
        verified = {step.step_id for step in goal.steps if step.state is StepState.VERIFIED}
        return tuple(
            step.step_id
            for step in goal.steps
            if step.state in {StepState.PLANNED, StepState.READY_FOR_REVIEW}
            and set(step.depends_on) <= verified
        )

    def _authorized_goal(self, goal_id: str, principal: Principal) -> GoalRecord:
        self._require_principal(principal)
        goal = self._store.get(goal_id)
        if goal is None:
            raise GoalServiceError("unknown_goal", f"unknown goal: {goal_id}")
        if goal.scope_id not in set(self._visible_scope_ids(principal)):
            raise GoalServiceError("out_of_scope", "goal scope is not visible to the principal")
        if goal.principal_id != principal.actor_id and principal.role_tier < RoleTier.ADMIN:
            raise GoalServiceError("wrong_role_tier", "only the goal owner or an administrator can change it")
        return goal

    def _require_actor(self, principal: Principal, scope_id: str) -> None:
        self._require_principal(principal)
        if principal.role_tier < RoleTier.MEMBER:
            raise GoalServiceError("wrong_role_tier", "a member or higher role is required")
        if scope_id not in set(self._visible_scope_ids(principal)):
            raise GoalServiceError("out_of_scope", "goal scope is not visible to the principal")

    @staticmethod
    def _require_principal(principal: Principal) -> None:
        if not isinstance(principal, Principal):
            raise GoalServiceError("invalid_principal", "a governed Principal is required")

    @staticmethod
    def _validate_steps(steps: tuple[GoalStepRecord, ...], scope_id: str) -> None:
        ids = [step.step_id for step in steps]
        if not ids:
            raise GoalServiceError("empty_goal", "a goal must contain at least one step")
        if len(ids) != len(set(ids)):
            raise GoalServiceError("duplicate_step", "goal step IDs must be unique")
        known = set(ids)
        for step in steps:
            if step.scope_id != scope_id:
                raise GoalServiceError("scope_mismatch", "every goal step must use the goal scope")
            if step.operation_ref is not None and not step.source_refs:
                raise GoalServiceError("missing_evidence", f"step {step.step_id} has no evidence reference")
            if any(dep not in known for dep in step.depends_on):
                raise GoalServiceError("unknown_dependency", f"step {step.step_id} has an unknown dependency")
        graph = {step.step_id: set(step.depends_on) for step in steps}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(step_id: str) -> bool:
            if step_id in visiting:
                return True
            if step_id in visited:
                return False
            visiting.add(step_id)
            if any(visit(dep) for dep in graph[step_id]):
                return True
            visiting.remove(step_id)
            visited.add(step_id)
            return False

        if any(visit(step_id) for step_id in graph):
            raise GoalServiceError("dependency_cycle", "goal step dependencies must be acyclic")


__all__ = ["GoalService", "GoalServiceError"]
