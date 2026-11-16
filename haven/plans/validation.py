"""Fail-closed validation for assistant plan proposals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from haven.core.consequence import ConsequenceClass

from .contracts import AssistantPlan, PlanStep


@dataclass(frozen=True)
class PlanValidationError(ValueError):
    code: str
    detail: str

    def __post_init__(self) -> None:
        ValueError.__init__(self, f"{self.code}: {self.detail}")


# This table is intentionally small and explicit.  Adding a capability is a
# reviewed policy change, not something a model can do by naming a new string.
ALLOWED_CAPABILITIES: Mapping[str, frozenset[str]] = {
    "tasks": frozenset({"task.create", "task.update", "task.complete"}),
    "projects": frozenset({"project.update", "project.attach"}),
    "computer": frozenset({"filesystem.copy", "filesystem.move", "filesystem.rename"}),
    "home": frozenset({"device.request"}),
    "comms": frozenset({"email.send", "email.delete"}),
    "calendar": frozenset({"calendar.create", "calendar.update", "calendar.delete"}),
    "automation": frozenset({"automation.propose"}),
}

_REVISION_REQUIRED = frozenset(
    {
        "task.update",
        "task.complete",
        "project.update",
        "project.attach",
        "filesystem.copy",
        "filesystem.move",
        "filesystem.rename",
        "device.request",
        "email.send",
        "email.delete",
        "calendar.update",
        "calendar.delete",
    }
)


def _step_cycle(steps: tuple[PlanStep, ...]) -> bool:
    graph = {step.step_id: tuple(step.depends_on) for step in steps}
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(step_id: str) -> bool:
        if step_id in visiting:
            return True
        if step_id in visited:
            return False
        visiting.add(step_id)
        if any(visit(dependency) for dependency in graph[step_id]):
            return True
        visiting.remove(step_id)
        visited.add(step_id)
        return False

    return any(visit(step_id) for step_id in graph)


def validate_plan(
    plan: AssistantPlan,
    *,
    visible_scope_ids: tuple[str, ...] | list[str] | set[str],
    current_revisions: Mapping[str, int] | None = None,
) -> None:
    """Validate a proposal without dispatching or persisting anything."""

    if not isinstance(plan, AssistantPlan):
        raise PlanValidationError("malformed_plan", "plan must be an AssistantPlan")
    visible = {scope for scope in visible_scope_ids if isinstance(scope, str) and scope.strip()}
    if not visible:
        raise PlanValidationError("out_of_scope", "the principal has no visible scope")
    if not plan.steps:
        raise PlanValidationError("empty_plan", "a plan must contain at least one step")
    ids = [step.step_id for step in plan.steps]
    if len(ids) != len(set(ids)):
        raise PlanValidationError("duplicate_step", "step IDs must be unique")
    known_ids = set(ids)
    for step in plan.steps:
        if step.scope_id not in visible:
            raise PlanValidationError("out_of_scope", f"step {step.step_id} targets a hidden scope")
        if not step.source_refs and step.kind not in {"ask_human", "clarification"}:
            raise PlanValidationError("missing_evidence", f"step {step.step_id} has no source reference")
        if any(dependency not in known_ids for dependency in step.depends_on):
            raise PlanValidationError("unknown_dependency", f"step {step.step_id} depends on an unknown step")
        if step.requested_operation is None:
            continue
        operation = step.requested_operation
        if operation.domain != step.domain:
            raise PlanValidationError("domain_mismatch", f"step {step.step_id} and operation use different domains")
        if operation.scope_id != step.scope_id:
            raise PlanValidationError("scope_mismatch", f"step {step.step_id} and operation use different scopes")
        if operation.target_ref != step.target_ref:
            raise PlanValidationError("target_mismatch", f"step {step.step_id} and operation use different targets")
        allowed = ALLOWED_CAPABILITIES.get(operation.domain, frozenset())
        if operation.capability not in allowed:
            raise PlanValidationError(
                "unsupported_capability",
                f"{operation.domain}.{operation.capability} is not an approved plan capability",
            )
        if operation.capability in _REVISION_REQUIRED and operation.target_revision is None:
            raise PlanValidationError(
                "missing_target_revision",
                f"{operation.capability} requires a target revision before review",
            )
        if current_revisions is not None and operation.target_ref is not None and operation.target_revision is not None:
            current = current_revisions.get(operation.target_ref)
            if current is None:
                raise PlanValidationError("unknown_target", f"no current revision exists for {operation.target_ref}")
            if current != operation.target_revision:
                raise PlanValidationError("stale_revision", f"{operation.target_ref} changed after the plan was drafted")
    if _step_cycle(plan.steps):
        raise PlanValidationError("dependency_cycle", "plan step dependencies must be acyclic")


__all__ = ["ALLOWED_CAPABILITIES", "PlanValidationError", "validate_plan"]
