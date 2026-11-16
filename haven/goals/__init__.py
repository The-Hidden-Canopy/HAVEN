"""Durable, human-governed goal coordination.

The goal runner records intent, receipts and unknown outcomes; it does not
become a new side-effect authority.  Domain actions still belong to the
existing Task/Project/Computer/Comms/Home services.
"""

from .contracts import (
    GoalCheckpoint,
    GoalEvent,
    GoalRecord,
    GoalRunRecord,
    GoalState,
    GoalStepRecord,
    GOAL_TRANSITIONS,
    RunOutcome,
    StepState,
)
from .service import GoalService, GoalServiceError
from .store import GoalStore

__all__ = [
    "GoalCheckpoint",
    "GoalEvent",
    "GoalRecord",
    "GoalRunRecord",
    "GoalService",
    "GoalServiceError",
    "GoalState",
    "GoalStepRecord",
    "GoalStore",
    "GOAL_TRANSITIONS",
    "RunOutcome",
    "StepState",
]
