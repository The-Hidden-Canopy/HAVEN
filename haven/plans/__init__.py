"""Reviewable assistant plans.

Plans are durable-looking proposal values only in this first slice.  The
validator rejects unsupported operations and unsafe graph shapes before any
future dispatcher is allowed to call an existing domain service.
"""

from .contracts import (
    AssistantPlan,
    PlanStatus,
    PlanStep,
    RequestedOperation,
)
from .validation import PlanValidationError, validate_plan

__all__ = [
    "AssistantPlan",
    "PlanStatus",
    "PlanStep",
    "PlanValidationError",
    "RequestedOperation",
    "validate_plan",
]
