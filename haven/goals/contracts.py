"""Typed goal, step, run and checkpoint records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from haven.core.consequence import ConsequenceClass
from haven.core.time import require_aware_utc


def _text(value: object, *, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class GoalState(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    WAITING_FOR_EVIDENCE = "waiting_for_evidence"
    READY_FOR_REVIEW = "ready_for_review"
    BLOCKED_UNAVAILABLE = "blocked_unavailable"
    AWAITING_HUMAN = "awaiting_human"
    RUNNING_ONE_STEP = "running_one_step"
    VERIFIED = "verified"
    FAILED = "failed"
    UNKNOWN_OUTCOME = "unknown_outcome"
    RECONCILE = "reconcile"
    NEXT_STEP = "next_step"
    COMPLETED = "completed"
    PAUSED = "paused"
    CANCELLED = "cancelled"


GOAL_TRANSITIONS = {
    GoalState.DRAFT: frozenset({GoalState.ACTIVE, GoalState.CANCELLED}),
    GoalState.ACTIVE: frozenset(
        {
            GoalState.WAITING_FOR_EVIDENCE,
            GoalState.READY_FOR_REVIEW,
            GoalState.AWAITING_HUMAN,
            GoalState.RUNNING_ONE_STEP,
            GoalState.PAUSED,
            GoalState.CANCELLED,
        }
    ),
    GoalState.WAITING_FOR_EVIDENCE: frozenset(
        {GoalState.ACTIVE, GoalState.READY_FOR_REVIEW, GoalState.BLOCKED_UNAVAILABLE, GoalState.PAUSED, GoalState.CANCELLED}
    ),
    GoalState.READY_FOR_REVIEW: frozenset({GoalState.AWAITING_HUMAN, GoalState.RUNNING_ONE_STEP, GoalState.PAUSED, GoalState.CANCELLED}),
    GoalState.BLOCKED_UNAVAILABLE: frozenset({GoalState.ACTIVE, GoalState.WAITING_FOR_EVIDENCE, GoalState.PAUSED, GoalState.CANCELLED}),
    GoalState.AWAITING_HUMAN: frozenset({GoalState.ACTIVE, GoalState.READY_FOR_REVIEW, GoalState.PAUSED, GoalState.CANCELLED}),
    GoalState.RUNNING_ONE_STEP: frozenset({GoalState.VERIFIED, GoalState.FAILED, GoalState.UNKNOWN_OUTCOME, GoalState.RECONCILE}),
    GoalState.VERIFIED: frozenset({GoalState.NEXT_STEP, GoalState.COMPLETED, GoalState.PAUSED}),
    GoalState.FAILED: frozenset({GoalState.READY_FOR_REVIEW, GoalState.PAUSED, GoalState.CANCELLED}),
    GoalState.UNKNOWN_OUTCOME: frozenset({GoalState.RECONCILE, GoalState.PAUSED}),
    GoalState.RECONCILE: frozenset({GoalState.VERIFIED, GoalState.FAILED, GoalState.READY_FOR_REVIEW, GoalState.PAUSED}),
    GoalState.NEXT_STEP: frozenset({GoalState.RUNNING_ONE_STEP, GoalState.READY_FOR_REVIEW, GoalState.COMPLETED, GoalState.PAUSED, GoalState.CANCELLED}),
    GoalState.PAUSED: frozenset({GoalState.ACTIVE, GoalState.READY_FOR_REVIEW, GoalState.CANCELLED}),
    GoalState.COMPLETED: frozenset(),
    GoalState.CANCELLED: frozenset(),
}


class StepState(str, Enum):
    PLANNED = "planned"
    READY_FOR_REVIEW = "ready_for_review"
    RUNNING = "running"
    VERIFIED = "verified"
    FAILED = "failed"
    UNKNOWN_OUTCOME = "unknown_outcome"
    BLOCKED = "blocked"
    DECLINED = "declined"
    CANCELLED = "cancelled"


class RunOutcome(str, Enum):
    DISPATCH_INTENDED = "dispatch_intended"
    VERIFIED = "verified"
    FAILED = "failed"
    UNKNOWN_OUTCOME = "unknown_outcome"


@dataclass(frozen=True)
class GoalStepRecord:
    step_id: str
    scope_id: str
    kind: str
    operation_ref: str | None
    source_refs: tuple[str, ...]
    depends_on: tuple[str, ...] = ()
    consequence_class: ConsequenceClass = ConsequenceClass.READ_ONLY
    state: StepState = StepState.PLANNED
    required_human_approval: bool = True
    target_ref: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("step_id", "scope_id", "kind"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), name=field_name))
        if self.operation_ref is not None:
            object.__setattr__(self, "operation_ref", _text(self.operation_ref, name="operation_ref"))
        if self.target_ref is not None:
            object.__setattr__(self, "target_ref", _text(self.target_ref, name="target_ref"))
        object.__setattr__(self, "source_refs", tuple(self.source_refs))
        object.__setattr__(self, "depends_on", tuple(self.depends_on))
        if any(not isinstance(ref, str) or not ref.strip() for ref in (*self.source_refs, *self.depends_on)):
            raise ValueError("source_refs and depends_on must contain non-empty strings")
        if not isinstance(self.consequence_class, ConsequenceClass):
            raise ValueError("consequence_class must be a ConsequenceClass")
        if not isinstance(self.state, StepState):
            raise ValueError("state must be a StepState")
        if not isinstance(self.required_human_approval, bool):
            raise ValueError("required_human_approval must be a boolean")


@dataclass(frozen=True)
class GoalRecord:
    goal_id: str
    principal_id: str
    scope_id: str
    objective: str
    status: GoalState
    created_at: datetime
    updated_at: datetime
    steps: tuple[GoalStepRecord, ...]
    deadline_at: datetime | None = None
    origin: str = "user"
    plan_id: str | None = None
    revision: int = 0

    def __post_init__(self) -> None:
        for field_name in ("goal_id", "principal_id", "scope_id", "objective", "origin"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), name=field_name))
        if self.plan_id is not None:
            object.__setattr__(self, "plan_id", _text(self.plan_id, name="plan_id"))
        if not isinstance(self.status, GoalState):
            raise ValueError("status must be a GoalState")
        object.__setattr__(self, "created_at", require_aware_utc(self.created_at, name="created_at"))
        object.__setattr__(self, "updated_at", require_aware_utc(self.updated_at, name="updated_at"))
        if self.deadline_at is not None:
            object.__setattr__(self, "deadline_at", require_aware_utc(self.deadline_at, name="deadline_at"))
        object.__setattr__(self, "steps", tuple(self.steps))
        if any(not isinstance(step, GoalStepRecord) for step in self.steps):
            raise ValueError("steps must contain GoalStepRecord values")
        if not isinstance(self.revision, int) or isinstance(self.revision, bool) or self.revision < 0:
            raise ValueError("revision must be a non-negative integer")


@dataclass(frozen=True)
class GoalRunRecord:
    run_id: str
    goal_id: str
    step_id: str
    attempt: int
    idempotency_key: str
    requested_by: str
    state: RunOutcome
    started_at: datetime
    completed_at: datetime | None = None
    receipt_id: str | None = None
    safe_reason: str = ""
    reconciliation_required: bool = False

    def __post_init__(self) -> None:
        for field_name in ("run_id", "goal_id", "step_id", "idempotency_key", "requested_by"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), name=field_name))
        if not isinstance(self.attempt, int) or isinstance(self.attempt, bool) or self.attempt <= 0:
            raise ValueError("attempt must be a positive integer")
        if not isinstance(self.state, RunOutcome):
            raise ValueError("state must be a RunOutcome")
        object.__setattr__(self, "started_at", require_aware_utc(self.started_at, name="started_at"))
        if self.completed_at is not None:
            object.__setattr__(self, "completed_at", require_aware_utc(self.completed_at, name="completed_at"))
        if self.receipt_id is not None:
            object.__setattr__(self, "receipt_id", _text(self.receipt_id, name="receipt_id"))
        if not isinstance(self.safe_reason, str):
            raise ValueError("safe_reason must be a string")
        if not isinstance(self.reconciliation_required, bool):
            raise ValueError("reconciliation_required must be a boolean")


@dataclass(frozen=True)
class GoalCheckpoint:
    goal_id: str
    source_revisions: tuple[tuple[str, int], ...]
    unresolved: tuple[str, ...]
    runnable_frontier: tuple[str, ...]
    reconciliation_watermark: str | None
    updated_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "goal_id", _text(self.goal_id, name="goal_id"))
        object.__setattr__(self, "source_revisions", tuple(self.source_revisions))
        object.__setattr__(self, "unresolved", tuple(self.unresolved))
        object.__setattr__(self, "runnable_frontier", tuple(self.runnable_frontier))
        if any(not isinstance(ref, str) or not ref.strip() for ref, _ in self.source_revisions):
            raise ValueError("source revision refs must be non-empty")
        if any(not isinstance(revision, int) or isinstance(revision, bool) or revision < 0 for _, revision in self.source_revisions):
            raise ValueError("source revisions must be non-negative integers")
        if any(not isinstance(value, str) or not value.strip() for value in (*self.unresolved, *self.runnable_frontier)):
            raise ValueError("checkpoint refs must be non-empty strings")
        object.__setattr__(self, "updated_at", require_aware_utc(self.updated_at, name="updated_at"))


@dataclass(frozen=True)
class GoalEvent:
    event_id: str
    goal_id: str
    scope_id: str
    actor_id: str
    event_type: str
    occurred_at: datetime
    from_state: str | None
    to_state: str | None
    reason: str
    correlation_id: str
    run_id: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("event_id", "goal_id", "scope_id", "actor_id", "event_type", "correlation_id"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), name=field_name))
        if self.from_state is not None:
            object.__setattr__(self, "from_state", _text(self.from_state, name="from_state"))
        if self.to_state is not None:
            object.__setattr__(self, "to_state", _text(self.to_state, name="to_state"))
        if self.run_id is not None:
            object.__setattr__(self, "run_id", _text(self.run_id, name="run_id"))
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("reason must be a non-empty string")
        object.__setattr__(self, "occurred_at", require_aware_utc(self.occurred_at, name="occurred_at"))


__all__ = [
    "GoalCheckpoint",
    "GoalEvent",
    "GoalRecord",
    "GoalRunRecord",
    "GoalState",
    "GOAL_TRANSITIONS",
    "GoalStepRecord",
    "RunOutcome",
    "StepState",
]
