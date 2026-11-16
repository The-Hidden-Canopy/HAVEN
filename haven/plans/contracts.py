"""Typed, reviewable plan values with no execution shortcut."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Mapping

from haven.core.consequence import ConsequenceClass


def _text(value: object, *, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _params(value: Mapping[str, Any] | Iterable[tuple[str, Any]]) -> tuple[tuple[str, Any], ...]:
    items = tuple(value.items()) if isinstance(value, Mapping) else tuple(value)
    seen: set[str] = set()
    result: list[tuple[str, Any]] = []
    for key, item in items:
        key = _text(key, name="operation argument name")
        if key in seen:
            raise ValueError(f"duplicate operation argument: {key}")
        seen.add(key)
        result.append((key, item))
    return tuple(sorted(result, key=lambda pair: pair[0]))


class PlanStatus(str, Enum):
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REVOKED = "revoked"


@dataclass(frozen=True)
class RequestedOperation:
    """A typed operation name, never an executable string or callable."""

    domain: str
    capability: str
    target_ref: str | None
    scope_id: str
    consequence_class: ConsequenceClass
    target_revision: int | None = None
    args: tuple[tuple[str, Any], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "domain", _text(self.domain, name="operation domain"))
        object.__setattr__(self, "capability", _text(self.capability, name="operation capability"))
        object.__setattr__(self, "scope_id", _text(self.scope_id, name="operation scope_id"))
        if self.target_ref is not None:
            object.__setattr__(self, "target_ref", _text(self.target_ref, name="operation target_ref"))
        if not isinstance(self.consequence_class, ConsequenceClass):
            raise ValueError("consequence_class must be a ConsequenceClass")
        if self.target_revision is not None and (
            not isinstance(self.target_revision, int)
            or isinstance(self.target_revision, bool)
            or self.target_revision < 0
        ):
            raise ValueError("target_revision must be a non-negative integer or None")
        object.__setattr__(self, "args", _params(self.args))


@dataclass(frozen=True)
class PlanStep:
    step_id: str
    kind: str
    domain: str
    target_ref: str | None
    source_refs: tuple[str, ...]
    depends_on: tuple[str, ...]
    scope_id: str
    consequence_class: ConsequenceClass
    estimated_consequence: str
    requested_operation: RequestedOperation | None = None
    required_approval: str = "review"

    def __post_init__(self) -> None:
        for field_name in ("step_id", "kind", "domain", "scope_id", "estimated_consequence"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), name=field_name))
        if self.target_ref is not None:
            object.__setattr__(self, "target_ref", _text(self.target_ref, name="target_ref"))
        object.__setattr__(self, "source_refs", tuple(self.source_refs))
        object.__setattr__(self, "depends_on", tuple(self.depends_on))
        if any(not isinstance(value, str) or not value.strip() for value in (*self.source_refs, *self.depends_on)):
            raise ValueError("source_refs and depends_on must contain non-empty strings")
        if not isinstance(self.consequence_class, ConsequenceClass):
            raise ValueError("consequence_class must be a ConsequenceClass")
        if self.required_approval not in {"none", "review", "domain_confirmation"}:
            raise ValueError("required_approval must be none, review, or domain_confirmation")
        if self.requested_operation is not None and not isinstance(self.requested_operation, RequestedOperation):
            raise ValueError("requested_operation must be a RequestedOperation or None")


@dataclass(frozen=True)
class AssistantPlan:
    plan_id: str
    goal_id: str | None
    principal_id: str
    objective: str
    context_snapshot_ref: str
    steps: tuple[PlanStep, ...]
    unresolved: tuple[str, ...] = ()
    version: int = 1
    status: PlanStatus = PlanStatus.DRAFT

    def __post_init__(self) -> None:
        for field_name in ("plan_id", "principal_id", "objective", "context_snapshot_ref"):
            object.__setattr__(self, field_name, _text(getattr(self, field_name), name=field_name))
        if self.goal_id is not None:
            object.__setattr__(self, "goal_id", _text(self.goal_id, name="goal_id"))
        object.__setattr__(self, "steps", tuple(self.steps))
        if any(not isinstance(step, PlanStep) for step in self.steps):
            raise ValueError("steps must contain PlanStep values")
        object.__setattr__(self, "unresolved", tuple(self.unresolved))
        if any(not isinstance(value, str) or not value.strip() for value in self.unresolved):
            raise ValueError("unresolved must contain non-empty strings")
        if not isinstance(self.version, int) or isinstance(self.version, bool) or self.version <= 0:
            raise ValueError("version must be a positive integer")
        if not isinstance(self.status, PlanStatus):
            raise ValueError("status must be a PlanStatus")


__all__ = ["AssistantPlan", "PlanStatus", "PlanStep", "RequestedOperation"]
