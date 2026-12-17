"""Deterministic, scope-derived context assembly over existing stores."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Protocol
from uuid import uuid4

from haven.core.domain import Principal
from haven.core.time import require_aware_utc
from haven.domains.projects.models import ProjectRecord
from haven.domains.projects.store import ProjectStore
from haven.domains.tasks.models import TaskRecord
from haven.domains.tasks.store import TaskStore
from haven.knowledge.claims import Claim, ClaimState, is_stale
from haven.knowledge.store import ClaimStore
from haven.resources.models import ResourceRecord
from haven.resources.store import ResourceStore
from haven.search import HavenSearchService, SearchQuery

from .contracts import ContextBundle, ContextRequest, EvidenceKind, EvidenceSlice, Freshness


class _IdentityBoundary(Protocol):
    principal_id: str

    def current_principal(self) -> Principal:
        ...

    def visible_scope_ids(self, *, now: datetime | None = None) -> tuple[str, ...]:
        ...


class ContextAssemblyError(ValueError):
    """A read request was not valid at the identity or budget boundary."""


@dataclass(frozen=True)
class _Candidate:
    slice: EvidenceSlice
    score: float


_KNOWN_DOMAINS = ("projects", "tasks", "resources", "claims")
_DEFAULT_DOMAINS = frozenset(_KNOWN_DOMAINS)


def _excerpt(value: str, *, limit: int) -> str:
    value = " ".join(str(value).split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)].rstrip() + "…"


def _match_score(query: str, *values: str) -> tuple[float, str] | None:
    needle = query.casefold()
    for value in values:
        if needle in value.casefold():
            return 1.0, "matched title or primary text"
    return None


class ContextAssembler:
    """Assemble bounded evidence without accepting caller-chosen scopes.

    All inputs are existing read stores.  This class never calls a mutation
    service, admits a graph edge, invokes a model, or interprets model text as
    an instruction.
    """

    def __init__(
        self,
        *,
        identity: _IdentityBoundary,
        resources: ResourceStore,
        projects: ProjectStore | None = None,
        tasks: TaskStore | None = None,
        claims: ClaimStore | None = None,
        search: HavenSearchService | None = None,
        clock=None,
    ) -> None:
        self._identity = identity
        self._resources = resources
        self._projects = projects
        self._tasks = tasks
        self._claims = claims
        self._search = search
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def assemble(self, request: ContextRequest) -> ContextBundle:
        if not isinstance(request, ContextRequest):
            raise ContextAssemblyError("request must be a ContextRequest")
        principal = self._identity.current_principal()
        if request.principal_id is not None and request.principal_id != principal.actor_id:
            raise ContextAssemblyError("principal is not the authenticated local principal")
        authorization_time = require_aware_utc(self._clock(), name="authorization time")
        now = require_aware_utc(request.as_of or authorization_time, name="assembly time")
        visible_scopes = tuple(self._identity.visible_scope_ids(now=authorization_time))
        if not visible_scopes:
            # An empty membership set is a valid, safe result, not a reason to
            # search all stores.  The principal still gets a bundle with no
            # slices and all requested local domains marked unavailable.
            domains = self._requested_domains(request)
            return ContextBundle(
                query_id=f"context:{uuid4()}",
                principal_id=principal.actor_id,
                created_at=authorization_time,
                slices=(),
                unavailable_domains=tuple(domains),
                filter_policy_version="context-1",
                as_of=request.as_of,
            )

        cutoff = min(now, authorization_time)
        domains = self._requested_domains(request)
        candidates: list[_Candidate] = []
        unavailable: list[str] = [domain for domain in domains if domain not in _KNOWN_DOMAINS]
        if "projects" in domains:
            if self._projects is None:
                unavailable.append("projects")
            else:
                candidates.extend(self._projects_candidates(request, visible_scopes, cutoff=cutoff))
        if "tasks" in domains:
            if self._tasks is None:
                unavailable.append("tasks")
            else:
                candidates.extend(self._tasks_candidates(request, visible_scopes, cutoff=cutoff))
        if "resources" in domains:
            candidates.extend(self._resource_candidates(request, visible_scopes, cutoff=cutoff))
        if "claims" in domains:
            if self._claims is None:
                unavailable.append("claims")
            else:
                candidates.extend(self._claim_candidates(request, visible_scopes, now=now, cutoff=cutoff))

        # A stable tie-breaker makes the bundle reproducible and keeps model
        # routing/evaluation from depending on SQLite row order.
        candidates.sort(key=lambda candidate: (-candidate.score, candidate.slice.ref))
        slices: list[EvidenceSlice] = []
        used_chars = 0
        truncated = False
        for candidate in candidates:
            item = candidate.slice
            cost = len(item.title) + len(item.excerpt)
            if len(slices) >= request.max_items or used_chars + cost > request.max_context_chars:
                truncated = True
                continue
            slices.append(item)
            used_chars += cost

        current_principal = self._identity.current_principal()
        current_scopes = set(self._identity.visible_scope_ids(now=require_aware_utc(
            self._clock(), name="authorization time")))
        if current_principal != principal or not set(visible_scopes) <= current_scopes:
            raise ContextAssemblyError("authorization changed during context assembly")

        return ContextBundle(
            query_id=f"context:{uuid4()}",
            principal_id=principal.actor_id,
            created_at=authorization_time,
            slices=tuple(slices),
            unavailable_domains=tuple(sorted(set(unavailable))),
            truncated=truncated,
            filter_policy_version="context-1",
            as_of=request.as_of,
        )

    @staticmethod
    def _requested_domains(request: ContextRequest) -> tuple[str, ...]:
        if not request.domain_hints:
            return _KNOWN_DOMAINS
        # Unknown hints are explicitly unavailable rather than silently
        # ignored; this prevents a caller from believing a connector ran.
        return tuple(dict.fromkeys(request.domain_hints))

    def _projects_candidates(self, request: ContextRequest, scopes: tuple[str, ...], *, cutoff: datetime) -> list[_Candidate]:
        assert self._projects is not None
        result: list[_Candidate] = []
        for record in self._projects.list_visible(scopes):
            match = _match_score(request.query, record.title, record.description)
            if match is None:
                continue
            score, reason = match
            result.append(
                _Candidate(
                    EvidenceSlice(
                        ref=f"project:{record.project_id}",
                        scope_id=record.scope_id,
                        domain="projects",
                        title=record.title,
                        excerpt=_excerpt(record.description or record.status, limit=request.max_excerpt_chars),
                        evidence_kind=EvidenceKind.OBSERVED,
                        freshness=Freshness.UNKNOWN if record.updated_at > cutoff else Freshness.FRESH,
                        source_refs=(f"project:{record.project_id}",),
                        source_revision=record.revision,
                        recorded_at=record.updated_at,
                        ranking_reason=reason,
                    ),
                    score=score,
                )
            )
        return result

    def _tasks_candidates(self, request: ContextRequest, scopes: tuple[str, ...], *, cutoff: datetime) -> list[_Candidate]:
        assert self._tasks is not None
        result: list[_Candidate] = []
        for record in self._tasks.list_visible(scopes):
            match = _match_score(request.query, record.title, record.detail)
            if match is None:
                continue
            score, reason = match
            source_refs = self._safe_source_refs(
                (f"task:{record.task_id}",) + tuple(record.source_refs), scopes
            )
            result.append(
                _Candidate(
                    EvidenceSlice(
                        ref=f"task:{record.task_id}",
                        scope_id=record.scope_id,
                        domain="tasks",
                        title=record.title,
                        excerpt=_excerpt(record.detail or record.state, limit=request.max_excerpt_chars),
                        evidence_kind=EvidenceKind.OBSERVED,
                        freshness=Freshness.UNKNOWN if record.updated_at > cutoff else Freshness.FRESH,
                        source_refs=source_refs,
                        source_revision=record.revision,
                        recorded_at=record.updated_at,
                        task_state=record.state,
                        ranking_reason=reason,
                    ),
                    score=score,
                )
            )
        return result

    def _resource_candidates(self, request: ContextRequest, scopes: tuple[str, ...], *, cutoff: datetime) -> list[_Candidate]:
        result: list[_Candidate] = []
        if self._search is not None:
            hits = self._search.search(
                SearchQuery(
                    text=request.query,
                    scope_ids=scopes,
                    limit=request.max_items,
                    include_stale=request.include_stale,
                )
            )
            for hit in hits:
                record = self._resources.get(hit.resource_id)
                if record is not None and record.scope_id in scopes and (request.include_stale or not record.stale):
                    result.append(self._resource_candidate(record, hit.score, hit.reason, request, cutoff=cutoff))
            return result
        for record in self._resources.list_all():
            if record.scope_id not in scopes:
                continue
            if record.stale and not request.include_stale:
                continue
            match = _match_score(request.query, record.title, *(str(value) for _, value in record.metadata))
            if match is not None:
                score, reason = match
                result.append(self._resource_candidate(record, score, reason, request, cutoff=cutoff))
        return result

    def _resource_candidate(
        self, record: ResourceRecord, score: float, reason: str, request: ContextRequest, *, cutoff: datetime
    ) -> _Candidate:
        stale = bool(record.stale)
        return _Candidate(
            EvidenceSlice(
                ref=record.resource_id,
                scope_id=record.scope_id,
                domain="resources",
                title=record.title,
                excerpt=_excerpt(record.locator or record.resource_type, limit=request.max_excerpt_chars),
                evidence_kind=EvidenceKind.OBSERVED,
                freshness=Freshness.STALE if stale else Freshness.UNKNOWN if record.observed_at > cutoff else Freshness.FRESH,
                source_refs=(record.resource_id,),
                observed_at=record.observed_at,
                ranking_reason=reason,
            ),
            score=score,
        )

    def _claim_candidates(
        self, request: ContextRequest, scopes: tuple[str, ...], *, now: datetime, cutoff: datetime
    ) -> list[_Candidate]:
        assert self._claims is not None
        result: list[_Candidate] = []
        needle = request.query.casefold()
        for claim in self._claims.list_all():
            if claim.scope_id not in scopes or needle not in claim.proposition.casefold():
                continue
            stale = is_stale(claim, now=now)
            if stale and not request.include_stale:
                continue
            freshness = Freshness.STALE if stale else Freshness.FRESH
            if claim.state is ClaimState.UNAVAILABLE:
                freshness = Freshness.UNAVAILABLE
            elif freshness is Freshness.FRESH and (
                claim.created_at > cutoff or any(
                    (source := self._resources.get(ref)) is None
                    or source.scope_id not in scopes or source.stale or source.observed_at > cutoff
                    for ref in claim.source_refs
                )
            ):
                freshness = Freshness.UNKNOWN
            reason = "matched disputed knowledge claim" if claim.state is ClaimState.DISPUTED else "matched admitted claim"
            result.append(
                _Candidate(
                    EvidenceSlice(
                        ref=f"claim:{claim.claim_id}",
                        scope_id=claim.scope_id,
                        domain="claims",
                        title=claim.proposition,
                        excerpt=_excerpt(
                            "; ".join(self._safe_source_refs(claim.source_refs, scopes))
                            or "source unavailable",
                            limit=request.max_excerpt_chars,
                        ),
                        evidence_kind=EvidenceKind.ADMITTED_CLAIM,
                        freshness=freshness,
                        source_refs=self._safe_source_refs(claim.source_refs, scopes),
                        recorded_at=claim.created_at,
                        confidence=None if freshness in (Freshness.STALE, Freshness.UNAVAILABLE) else claim.confidence,
                        ranking_reason=reason,
                        claim_state=claim.state.value,
                    ),
                    score=0.8 * claim.confidence,
                )
            )
        return result

    def _safe_source_refs(self, refs: Iterable[str], scopes: tuple[str, ...]) -> tuple[str, ...]:
        """Keep only references that this principal can resolve now.

        A source-ref string is not permission by itself.  Unknown or
        cross-scope references are omitted instead of leaking identifiers to a
        model/source panel.  The owning slice's own ref is added by its
        adapter before this helper is called when appropriate.
        """

        visible = set(scopes)
        safe: list[str] = []
        for ref in refs:
            if not isinstance(ref, str) or not ref.strip() or ref in safe:
                continue
            resource = self._resources.get(ref)
            if resource is not None and resource.scope_id in visible:
                safe.append(ref)
                continue
            if ref.startswith("task:") and self._tasks is not None:
                task = self._tasks.get(ref.removeprefix("task:"))
                if task is not None and task.scope_id in visible:
                    safe.append(ref)
                    continue
            if ref.startswith("project:") and self._projects is not None:
                project = self._projects.get(ref.removeprefix("project:"))
                if project is not None and project.scope_id in visible:
                    safe.append(ref)
                    continue
            if ref.startswith("claim:") and self._claims is not None:
                claim = self._claims.get(ref.removeprefix("claim:"))
                if claim is not None and claim.scope_id in visible:
                    safe.append(ref)
        return tuple(safe)


__all__ = ["ContextAssembler", "ContextAssemblyError"]
