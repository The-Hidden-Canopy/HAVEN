"""SQLite persistence for the goal lifecycle and its audit stream."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from haven.core.consequence import ConsequenceClass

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


_SCHEMA = """
CREATE TABLE IF NOT EXISTS goals (
    goal_id TEXT PRIMARY KEY,
    scope_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS goals_scope ON goals(scope_id);
CREATE TABLE IF NOT EXISTS goal_runs (
    run_id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS goal_runs_goal ON goal_runs(goal_id);
CREATE TABLE IF NOT EXISTS goal_checkpoints (
    goal_id TEXT PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS goal_events (
    event_id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS goal_events_goal ON goal_events(goal_id, occurred_at);
"""


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _parse_dt(value: object, *, name: str) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{name} must be an ISO datetime string")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return parsed


def _aware(value: datetime, *, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return value.astimezone(timezone.utc)


def _step_to_dict(step: GoalStepRecord) -> dict:
    return {
        "step_id": step.step_id,
        "scope_id": step.scope_id,
        "kind": step.kind,
        "operation_ref": step.operation_ref,
        "source_refs": list(step.source_refs),
        "depends_on": list(step.depends_on),
        "consequence_class": step.consequence_class.value,
        "state": step.state.value,
        "required_human_approval": step.required_human_approval,
        "target_ref": step.target_ref,
    }


def _step_from_dict(payload: dict) -> GoalStepRecord:
    return GoalStepRecord(
        step_id=payload["step_id"],
        scope_id=payload["scope_id"],
        kind=payload["kind"],
        operation_ref=payload.get("operation_ref"),
        source_refs=tuple(payload.get("source_refs", ())),
        depends_on=tuple(payload.get("depends_on", ())),
        consequence_class=ConsequenceClass(payload.get("consequence_class", ConsequenceClass.READ_ONLY.value)),
        state=StepState(payload.get("state", StepState.PLANNED.value)),
        required_human_approval=bool(payload.get("required_human_approval", True)),
        target_ref=payload.get("target_ref"),
    )


def goal_to_dict(goal: GoalRecord) -> dict:
    return {
        "goal_id": goal.goal_id,
        "principal_id": goal.principal_id,
        "scope_id": goal.scope_id,
        "objective": goal.objective,
        "status": goal.status.value,
        "created_at": _dt(goal.created_at),
        "updated_at": _dt(goal.updated_at),
        "steps": [_step_to_dict(step) for step in goal.steps],
        "deadline_at": _dt(goal.deadline_at),
        "origin": goal.origin,
        "plan_id": goal.plan_id,
        "revision": goal.revision,
    }


def goal_from_dict(payload: object) -> GoalRecord:
    if not isinstance(payload, dict):
        raise ValueError("goal payload must be a mapping")
    return GoalRecord(
        goal_id=payload["goal_id"],
        principal_id=payload["principal_id"],
        scope_id=payload["scope_id"],
        objective=payload["objective"],
        status=GoalState(payload["status"]),
        created_at=_parse_dt(payload["created_at"], name="created_at"),
        updated_at=_parse_dt(payload["updated_at"], name="updated_at"),
        steps=tuple(_step_from_dict(item) for item in payload.get("steps", ())),
        deadline_at=_parse_dt(payload.get("deadline_at"), name="deadline_at"),
        origin=payload.get("origin", "user"),
        plan_id=payload.get("plan_id"),
        revision=int(payload.get("revision", 0)),
    )


def run_to_dict(run: GoalRunRecord) -> dict:
    return {
        "run_id": run.run_id,
        "goal_id": run.goal_id,
        "step_id": run.step_id,
        "attempt": run.attempt,
        "idempotency_key": run.idempotency_key,
        "requested_by": run.requested_by,
        "state": run.state.value,
        "started_at": _dt(run.started_at),
        "completed_at": _dt(run.completed_at),
        "receipt_id": run.receipt_id,
        "safe_reason": run.safe_reason,
        "reconciliation_required": run.reconciliation_required,
    }


def run_from_dict(payload: object) -> GoalRunRecord:
    if not isinstance(payload, dict):
        raise ValueError("goal run payload must be a mapping")
    return GoalRunRecord(
        run_id=payload["run_id"],
        goal_id=payload["goal_id"],
        step_id=payload["step_id"],
        attempt=int(payload["attempt"]),
        idempotency_key=payload["idempotency_key"],
        requested_by=payload["requested_by"],
        state=RunOutcome(payload["state"]),
        started_at=_parse_dt(payload["started_at"], name="started_at"),
        completed_at=_parse_dt(payload.get("completed_at"), name="completed_at"),
        receipt_id=payload.get("receipt_id"),
        safe_reason=payload.get("safe_reason", ""),
        reconciliation_required=bool(payload.get("reconciliation_required", False)),
    )


def checkpoint_to_dict(checkpoint: GoalCheckpoint) -> dict:
    return {
        "goal_id": checkpoint.goal_id,
        "source_revisions": [[ref, revision] for ref, revision in checkpoint.source_revisions],
        "unresolved": list(checkpoint.unresolved),
        "runnable_frontier": list(checkpoint.runnable_frontier),
        "reconciliation_watermark": checkpoint.reconciliation_watermark,
        "updated_at": _dt(checkpoint.updated_at),
    }


def checkpoint_from_dict(payload: object) -> GoalCheckpoint:
    if not isinstance(payload, dict):
        raise ValueError("goal checkpoint payload must be a mapping")
    return GoalCheckpoint(
        goal_id=payload["goal_id"],
        source_revisions=tuple((item[0], int(item[1])) for item in payload.get("source_revisions", ())),
        unresolved=tuple(payload.get("unresolved", ())),
        runnable_frontier=tuple(payload.get("runnable_frontier", ())),
        reconciliation_watermark=payload.get("reconciliation_watermark"),
        updated_at=_parse_dt(payload["updated_at"], name="updated_at"),
    )


def event_to_dict(event: GoalEvent) -> dict:
    return {
        "event_id": event.event_id,
        "goal_id": event.goal_id,
        "scope_id": event.scope_id,
        "actor_id": event.actor_id,
        "event_type": event.event_type,
        "occurred_at": _dt(event.occurred_at),
        "from_state": event.from_state,
        "to_state": event.to_state,
        "reason": event.reason,
        "correlation_id": event.correlation_id,
        "run_id": event.run_id,
    }


def event_from_dict(payload: object) -> GoalEvent:
    if not isinstance(payload, dict):
        raise ValueError("goal event payload must be a mapping")
    return GoalEvent(
        event_id=payload["event_id"],
        goal_id=payload["goal_id"],
        scope_id=payload["scope_id"],
        actor_id=payload["actor_id"],
        event_type=payload["event_type"],
        occurred_at=_parse_dt(payload["occurred_at"], name="occurred_at"),
        from_state=payload.get("from_state"),
        to_state=payload.get("to_state"),
        reason=payload["reason"],
        correlation_id=payload["correlation_id"],
        run_id=payload.get("run_id"),
    )


class GoalStore:
    """Append-audited goal persistence with transition-only live writes."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        conn = self._connect()
        try:
            conn.executescript(_SCHEMA)
            conn.commit()
        finally:
            conn.close()

    @property
    def path(self) -> Path:
        return self._path

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self._path))

    def get(self, goal_id: str) -> GoalRecord | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT data FROM goals WHERE goal_id = ?", (goal_id,)).fetchone()
            finally:
                conn.close()
        return goal_from_dict(json.loads(row[0])) if row else None

    def list_visible(self, scope_ids: tuple[str, ...] | list[str]) -> tuple[GoalRecord, ...]:
        records: list[GoalRecord] = []
        for scope_id in tuple(scope_ids):
            with self._lock:
                conn = self._connect()
                try:
                    rows = conn.execute("SELECT data FROM goals WHERE scope_id = ? ORDER BY goal_id", (scope_id,)).fetchall()
                finally:
                    conn.close()
            records.extend(goal_from_dict(json.loads(row[0])) for row in rows)
        return tuple(sorted(records, key=lambda goal: (goal.updated_at, goal.goal_id), reverse=True))

    def create(self, goal: GoalRecord, *, actor_id: str, reason: str, occurred_at: datetime, correlation_id: str) -> GoalRecord:
        return self.execute_transition(
            goal.goal_id,
            actor_id=actor_id,
            scope_id=goal.scope_id,
            expected_revision=0,
            next_state=goal.status,
            reason=reason,
            occurred_at=occurred_at,
            correlation_id=correlation_id,
            create=goal,
            event_type="goal.created",
        )

    def execute_transition(
        self,
        goal_id: str,
        *,
        actor_id: str,
        scope_id: str,
        expected_revision: int,
        next_state: GoalState,
        reason: str,
        occurred_at: datetime,
        correlation_id: str,
        create: GoalRecord | None = None,
        event_type: str = "goal.transition",
        allow_same_state: bool = False,
    ) -> GoalRecord:
        if not reason or not reason.strip():
            raise ValueError("goal transition requires a non-empty reason")
        if not isinstance(next_state, GoalState):
            raise ValueError("next_state must be a GoalState")
        occurred_at = _aware(occurred_at, name="occurred_at")
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT data FROM goals WHERE goal_id = ?", (goal_id,)).fetchone()
                if create is not None:
                    if row is not None:
                        raise ValueError(f"goal already exists: {goal_id}")
                    if create.goal_id != goal_id or create.scope_id != scope_id:
                        raise ValueError("created goal identity does not match transition")
                    if create.status is not GoalState.DRAFT or next_state is not GoalState.DRAFT:
                        raise ValueError("a new goal must enter the draft state first")
                    current = None
                    updated = replace(create, revision=max(1, create.revision + 1), updated_at=occurred_at)
                else:
                    if row is None:
                        raise ValueError(f"unknown goal: {goal_id}")
                    current = goal_from_dict(json.loads(row[0]))
                    if current.scope_id != scope_id:
                        raise ValueError("goal scope does not match transition scope")
                    if current.revision != expected_revision:
                        raise ValueError("stale goal revision")
                    if next_state != current.status and next_state not in GOAL_TRANSITIONS[current.status]:
                        raise ValueError(
                            f"invalid goal transition: {current.status.value} -> {next_state.value}"
                        )
                    if next_state == current.status and not allow_same_state:
                        raise ValueError("a goal transition must change state")
                    updated = replace(current, status=next_state, revision=current.revision + 1, updated_at=occurred_at)
                conn.execute(
                    "INSERT INTO goals(goal_id, scope_id, revision, data) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(goal_id) DO UPDATE SET scope_id=excluded.scope_id, revision=excluded.revision, data=excluded.data",
                    (updated.goal_id, updated.scope_id, updated.revision, json.dumps(goal_to_dict(updated))),
                )
                self._append_event_conn(
                    conn,
                    GoalEvent(
                        event_id=f"goal-event:{uuid4()}",
                        goal_id=goal_id,
                        scope_id=scope_id,
                        actor_id=actor_id,
                        event_type=event_type,
                        occurred_at=occurred_at,
                        from_state=current.status.value if current else None,
                        to_state=updated.status.value,
                        reason=reason.strip(),
                        correlation_id=correlation_id,
                    ),
                )
                conn.commit()
                return updated
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.close()

    def begin_run(
        self,
        *,
        goal_id: str,
        step_id: str,
        actor_id: str,
        scope_id: str,
        expected_revision: int,
        idempotency_key: str,
        occurred_at: datetime,
        correlation_id: str,
    ) -> tuple[GoalRunRecord, GoalRecord, bool]:
        """Record dispatch intent before a side effect; replay is idempotent."""

        occurred_at = _aware(occurred_at, name="occurred_at")
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                existing_row = conn.execute(
                    "SELECT data FROM goal_runs WHERE idempotency_key = ?", (idempotency_key,)
                ).fetchone()
                if existing_row is not None:
                    existing = run_from_dict(json.loads(existing_row[0]))
                    goal = self._get_conn(conn, existing.goal_id)
                    if goal is None:
                        raise ValueError("idempotent run refers to a missing goal")
                    conn.commit()
                    return existing, goal, False
                goal = self._get_conn(conn, goal_id)
                if goal is None:
                    raise ValueError(f"unknown goal: {goal_id}")
                if goal.scope_id != scope_id:
                    raise ValueError("goal scope does not match run scope")
                if goal.revision != expected_revision:
                    raise ValueError("stale goal revision")
                step_index = next((index for index, step in enumerate(goal.steps) if step.step_id == step_id), None)
                if step_index is None:
                    raise ValueError(f"unknown goal step: {step_id}")
                step = goal.steps[step_index]
                if step.state not in {StepState.PLANNED, StepState.READY_FOR_REVIEW}:
                    raise ValueError("goal step is not runnable")
                attempt_row = conn.execute(
                    "SELECT COALESCE(MAX(json_extract(data, '$.attempt')), 0) FROM goal_runs WHERE goal_id = ? AND json_extract(data, '$.step_id') = ?",
                    (goal_id, step_id),
                ).fetchone()
                attempt = int(attempt_row[0] or 0) + 1
                run = GoalRunRecord(
                    run_id=f"goal-run:{uuid4()}",
                    goal_id=goal_id,
                    step_id=step_id,
                    attempt=attempt,
                    idempotency_key=idempotency_key,
                    requested_by=actor_id,
                    state=RunOutcome.DISPATCH_INTENDED,
                    started_at=occurred_at,
                )
                next_steps = list(goal.steps)
                next_steps[step_index] = replace(step, state=StepState.RUNNING)
                updated = replace(
                    goal,
                    steps=tuple(next_steps),
                    status=GoalState.RUNNING_ONE_STEP,
                    revision=goal.revision + 1,
                    updated_at=occurred_at,
                )
                self._save_goal_conn(conn, updated)
                conn.execute(
                    "INSERT INTO goal_runs(run_id, goal_id, idempotency_key, data) VALUES (?, ?, ?, ?)",
                    (run.run_id, run.goal_id, run.idempotency_key, json.dumps(run_to_dict(run))),
                )
                self._append_event_conn(
                    conn,
                    GoalEvent(
                        event_id=f"goal-event:{uuid4()}",
                        goal_id=goal_id,
                        scope_id=scope_id,
                        actor_id=actor_id,
                        event_type="goal.dispatch_intended",
                        occurred_at=occurred_at,
                        from_state=goal.status.value,
                        to_state=updated.status.value,
                        reason="dispatch intent recorded before provider call",
                        correlation_id=correlation_id,
                        run_id=run.run_id,
                    ),
                )
                conn.commit()
                return run, updated, True
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.close()

    def finish_run(
        self,
        *,
        run_id: str,
        actor_id: str,
        scope_id: str,
        outcome: RunOutcome,
        occurred_at: datetime,
        correlation_id: str,
        receipt_id: str | None = None,
        safe_reason: str = "",
    ) -> tuple[GoalRunRecord, GoalRecord]:
        if outcome is RunOutcome.UNKNOWN_OUTCOME and not safe_reason.strip():
            raise ValueError("unknown outcome requires a safe reconciliation reason")
        occurred_at = _aware(occurred_at, name="occurred_at")
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT data FROM goal_runs WHERE run_id = ?", (run_id,)).fetchone()
                if row is None:
                    raise ValueError(f"unknown goal run: {run_id}")
                run = run_from_dict(json.loads(row[0]))
                goal = self._get_conn(conn, run.goal_id)
                if goal is None or goal.scope_id != scope_id:
                    raise ValueError("run scope is not visible")
                if run.state is not RunOutcome.DISPATCH_INTENDED:
                    conn.commit()
                    return run, goal
                step_index = next(index for index, step in enumerate(goal.steps) if step.step_id == run.step_id)
                step = goal.steps[step_index]
                step_state = {
                    RunOutcome.VERIFIED: StepState.VERIFIED,
                    RunOutcome.FAILED: StepState.FAILED,
                    RunOutcome.UNKNOWN_OUTCOME: StepState.UNKNOWN_OUTCOME,
                }.get(outcome)
                if step_state is None:
                    raise ValueError("dispatch_intended is not a terminal run outcome")
                goal_state = {
                    RunOutcome.VERIFIED: GoalState.VERIFIED,
                    RunOutcome.FAILED: GoalState.FAILED,
                    RunOutcome.UNKNOWN_OUTCOME: GoalState.RECONCILE,
                }[outcome]
                next_steps = list(goal.steps)
                next_steps[step_index] = replace(step, state=step_state)
                updated = replace(goal, steps=tuple(next_steps), status=goal_state, revision=goal.revision + 1, updated_at=occurred_at)
                finished = replace(
                    run,
                    state=outcome,
                    completed_at=occurred_at,
                    receipt_id=receipt_id,
                    safe_reason=safe_reason,
                    reconciliation_required=outcome is RunOutcome.UNKNOWN_OUTCOME,
                )
                self._save_goal_conn(conn, updated)
                conn.execute("UPDATE goal_runs SET data = ? WHERE run_id = ?", (json.dumps(run_to_dict(finished)), run_id))
                self._append_event_conn(
                    conn,
                    GoalEvent(
                        event_id=f"goal-event:{uuid4()}",
                        goal_id=goal.goal_id,
                        scope_id=scope_id,
                        actor_id=actor_id,
                        event_type=f"goal.run.{outcome.value}",
                        occurred_at=occurred_at,
                        from_state=goal.status.value,
                        to_state=updated.status.value,
                        reason=(safe_reason or f"provider outcome: {outcome.value}").strip(),
                        correlation_id=correlation_id,
                        run_id=run_id,
                    ),
                )
                conn.commit()
                return finished, updated
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.close()

    def save_checkpoint(
        self, checkpoint: GoalCheckpoint, *, actor_id: str, scope_id: str, expected_revision: int, correlation_id: str
    ) -> tuple[GoalCheckpoint, GoalRecord]:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                goal = self._get_conn(conn, checkpoint.goal_id)
                if goal is None:
                    raise ValueError(f"unknown goal: {checkpoint.goal_id}")
                if goal.scope_id != scope_id:
                    raise ValueError("checkpoint scope does not match goal scope")
                if goal.revision != expected_revision:
                    raise ValueError("stale goal revision")
                updated = replace(
                    goal,
                    revision=goal.revision + 1,
                    updated_at=_aware(checkpoint.updated_at, name="checkpoint time"),
                )
                self._save_goal_conn(conn, updated)
                conn.execute(
                    "INSERT INTO goal_checkpoints(goal_id, data) VALUES (?, ?) ON CONFLICT(goal_id) DO UPDATE SET data=excluded.data",
                    (checkpoint.goal_id, json.dumps(checkpoint_to_dict(checkpoint))),
                )
                self._append_event_conn(
                    conn,
                    GoalEvent(
                        event_id=f"goal-event:{uuid4()}",
                        goal_id=goal.goal_id,
                        scope_id=scope_id,
                        actor_id=actor_id,
                        event_type="goal.checkpoint.saved",
                        occurred_at=_aware(checkpoint.updated_at, name="checkpoint time"),
                        from_state=goal.status.value,
                        to_state=goal.status.value,
                        reason="goal checkpoint saved",
                        correlation_id=correlation_id,
                    ),
                )
                conn.commit()
                return checkpoint, updated
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.close()

    def checkpoint(self, goal_id: str) -> GoalCheckpoint | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT data FROM goal_checkpoints WHERE goal_id = ?", (goal_id,)).fetchone()
            finally:
                conn.close()
        return checkpoint_from_dict(json.loads(row[0])) if row else None

    def runs(self, goal_id: str) -> tuple[GoalRunRecord, ...]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT data FROM goal_runs WHERE goal_id = ? ORDER BY run_id", (goal_id,)).fetchall()
            finally:
                conn.close()
        return tuple(run_from_dict(json.loads(row[0])) for row in rows)

    def run_by_idempotency(self, idempotency_key: str) -> GoalRunRecord | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT data FROM goal_runs WHERE idempotency_key = ?", (idempotency_key,)
                ).fetchone()
            finally:
                conn.close()
        return run_from_dict(json.loads(row[0])) if row else None

    def events(self, goal_id: str) -> tuple[GoalEvent, ...]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT data FROM goal_events WHERE goal_id = ? ORDER BY rowid", (goal_id,)).fetchall()
            finally:
                conn.close()
        return tuple(event_from_dict(json.loads(row[0])) for row in rows)

    def append_domain_event(self, event: GoalEvent) -> None:
        """Append an audit event without changing goal state.

        Live lifecycle changes use :meth:`execute_transition`, which writes
        state and this event in one transaction.  This narrow method exists
        for importing/replaying an already validated event record and refuses
        duplicates rather than silently overwriting history.
        """

        with self._lock:
            conn = self._connect()
            try:
                goal = self._get_conn(conn, event.goal_id)
                if goal is None:
                    raise ValueError("cannot append an event for an unknown goal")
                if goal.scope_id != event.scope_id:
                    raise ValueError("goal event scope does not match goal scope")
                self._append_event_conn(conn, event)
                conn.commit()
            finally:
                conn.close()

    @staticmethod
    def _get_conn(conn: sqlite3.Connection, goal_id: str) -> GoalRecord | None:
        row = conn.execute("SELECT data FROM goals WHERE goal_id = ?", (goal_id,)).fetchone()
        return goal_from_dict(json.loads(row[0])) if row else None

    @staticmethod
    def _save_goal_conn(conn: sqlite3.Connection, goal: GoalRecord) -> None:
        conn.execute(
            "INSERT INTO goals(goal_id, scope_id, revision, data) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(goal_id) DO UPDATE SET scope_id=excluded.scope_id, revision=excluded.revision, data=excluded.data",
            (goal.goal_id, goal.scope_id, goal.revision, json.dumps(goal_to_dict(goal))),
        )

    @staticmethod
    def _append_event_conn(conn: sqlite3.Connection, event: GoalEvent) -> None:
        conn.execute(
            "INSERT INTO goal_events(event_id, goal_id, scope_id, occurred_at, data) VALUES (?, ?, ?, ?, ?)",
            (event.event_id, event.goal_id, event.scope_id, event.occurred_at.isoformat(), json.dumps(event_to_dict(event))),
        )


__all__ = [
    "GoalStore",
    "checkpoint_from_dict",
    "checkpoint_to_dict",
    "event_from_dict",
    "event_to_dict",
    "goal_from_dict",
    "goal_to_dict",
    "run_from_dict",
    "run_to_dict",
]
