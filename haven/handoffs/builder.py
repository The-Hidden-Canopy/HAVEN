"""Permission-bounded handoff construction.

The builder is deliberately read-only.  It resolves only records visible to
the authenticated principal, carries no provider locator or secret, and
records unresolved references instead of silently dropping them.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Callable, Iterable
from uuid import uuid4

from haven.knowledge.claims import Claim, is_stale
from haven.resources.models import ResourceRecord
from haven.domains.tasks.models import TaskRecord

from .models import (
    HANDOFF_SCHEMA_VERSION,
    HandoffEvidence,
    HandoffMode,
    HandoffPackage,
    package_hash,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("handoff references must be non-empty strings")
        value = value.strip()
        if value not in seen:
            seen.add(value)
            result.append(value)
    return tuple(result)


@dataclass(frozen=True)
class HandoffBuildResult:
    package: HandoffPackage
    unresolved: tuple[str, ...]


class HandoffBuilder:
    """Build a reference or redacted portable package from visible stores."""

    def __init__(
        self,
        *,
        resource_store=None,
        claim_store=None,
        task_store=None,
        visible_scope_ids: Callable[[str, datetime], Iterable[str]],
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._resources = resource_store
        self._claims = claim_store
        self._tasks = task_store
        self._visible_scope_ids = visible_scope_ids
        self._clock = clock

    def build(
        self,
        *,
        principal_id: str,
        source_scope_id: str,
        objective: str,
        summary: str,
        mode: HandoffMode = HandoffMode.REFERENCE,
        intended_target_scope: str | None = None,
        resource_refs: Iterable[str] = (),
        claim_refs: Iterable[str] = (),
        task_refs: Iterable[str] = (),
        decision_refs: Iterable[str] = (),
        handoff_id: str | None = None,
    ) -> HandoffBuildResult:
        now = self._clock()
        visible = set(self._visible_scope_ids(principal_id, now))
        if source_scope_id not in visible:
            raise PermissionError("principal cannot create a handoff from this scope")
        if not isinstance(mode, HandoffMode):
            mode = HandoffMode(mode)

        unresolved: list[str] = []
        accepted_resources: list[str] = []
        accepted_claims: list[str] = []
        accepted_tasks: list[str] = []
        portable_items: list[HandoffEvidence] = []

        visible_source_refs = self._visible_source_refs(visible)

        for ref in _unique(resource_refs):
            record = self._resources.get(ref) if self._resources is not None else None
            if not isinstance(record, ResourceRecord) or record.scope_id != source_scope_id:
                unresolved.append(f"resource:{ref}:unavailable_or_not_visible")
                continue
            accepted_resources.append(ref)
            if mode is HandoffMode.PORTABLE:
                portable_items.append(
                    HandoffEvidence(
                        kind="resource",
                        ref=record.resource_id,
                        scope_id=record.scope_id,
                        title=record.title,
                        body=f"resource_type={record.resource_type}",
                        observed_at=record.observed_at,
                        evidence_status="stale" if record.stale else "observed",
                        stale=record.stale,
                        content_hash=record.content_hash,
                    )
                )

        for ref in _unique(claim_refs):
            claim = self._claims.get(ref) if self._claims is not None else None
            if not isinstance(claim, Claim) or claim.scope_id != source_scope_id:
                unresolved.append(f"claim:{ref}:unavailable_or_not_visible")
                continue
            accepted_claims.append(ref)
            if mode is HandoffMode.PORTABLE:
                claim_sources = tuple(item for item in (*claim.source_refs, *claim.evidence_refs) if item in visible_source_refs)
                stale = is_stale(claim, now=now)
                portable_items.append(
                    HandoffEvidence(
                        kind="claim",
                        ref=claim.claim_id,
                        scope_id=claim.scope_id,
                        title="Claim",
                        body=claim.proposition,
                        source_refs=claim_sources,
                        observed_at=claim.created_at,
                        evidence_status=claim.state.value,
                        stale=stale,
                        content_hash=None,
                    )
                )

        for ref in _unique(task_refs):
            task = self._tasks.get(ref) if self._tasks is not None else None
            if not isinstance(task, TaskRecord) or task.scope_id != source_scope_id:
                unresolved.append(f"task:{ref}:unavailable_or_not_visible")
                continue
            accepted_tasks.append(ref)
            if mode is HandoffMode.PORTABLE:
                task_sources = tuple(item for item in task.source_refs if item in visible_source_refs)
                portable_items.append(
                    HandoffEvidence(
                        kind="task",
                        ref=task.task_id,
                        scope_id=task.scope_id,
                        title=task.title,
                        body=task.detail,
                        source_refs=task_sources,
                        observed_at=task.updated_at,
                        evidence_status=task.state,
                        stale=False,
                        content_hash=None,
                    )
                )

        for ref in _unique(decision_refs):
            unresolved.append(f"decision:{ref}:decision_store_not_available")

        package = HandoffPackage(
            schema_version=HANDOFF_SCHEMA_VERSION,
            handoff_id=handoff_id or f"handoff:{uuid4()}",
            source_scope_id=source_scope_id,
            objective=objective,
            summary=summary,
            created_by=principal_id,
            created_at=now,
            package_hash="pending",
            intended_target_scope=intended_target_scope,
            resource_refs=tuple(accepted_resources),
            claim_refs=tuple(accepted_claims),
            decision_refs=(),
            task_refs=tuple(accepted_tasks),
            unresolved=tuple(unresolved),
            permissions=(),
            mode=mode,
            portable_items=tuple(portable_items),
        )
        package = replace(package, package_hash=package_hash(package))
        return HandoffBuildResult(package=package, unresolved=tuple(unresolved))

    def _visible_source_refs(self, visible_scopes: set[str]) -> set[str]:
        refs: set[str] = set()
        if self._resources is not None:
            refs.update(record.resource_id for record in self._resources.list_all() if record.scope_id in visible_scopes)
        if self._claims is not None:
            refs.update(claim.claim_id for claim in self._claims.list_all() if claim.scope_id in visible_scopes)
        if self._tasks is not None:
            refs.update(task.task_id for scope in visible_scopes for task in self._tasks.list_by_scope(scope))
        return refs


__all__ = ["HandoffBuildResult", "HandoffBuilder"]
