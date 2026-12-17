"""Contracts for bounded, evidence-backed assistant context.

These values are a read-only presentation boundary.  They intentionally keep
evidence kind, freshness, scope and provenance separate so a stale claim or a
model candidate cannot be rendered as a current observed fact.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from haven.core.time import require_aware_utc
from haven.domains.tasks.models import TASK_STATES


def _require_text(value: str, *, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


class EvidenceKind(str, Enum):
    OBSERVED = "observed"
    USER_DECLARED = "user_declared"
    ADMITTED_CLAIM = "admitted_claim"
    MODEL_CANDIDATE = "model_candidate"


class Freshness(str, Enum):
    FRESH = "fresh"
    STALE = "stale"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ContextRequest:
    """A caller's read request.

    Scope IDs are intentionally absent.  The assembler derives them from the
    authenticated principal; accepting a caller-provided scope tuple here
    would create an easy-to-miss scope-widening path.
    """

    query: str
    principal_id: str | None = None
    domain_hints: tuple[str, ...] = ()
    max_items: int = 25
    max_excerpt_chars: int = 480
    max_context_chars: int = 12_000
    include_stale: bool = False
    as_of: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "query", _require_text(self.query, name="query"))
        if self.principal_id is not None:
            object.__setattr__(self, "principal_id", _require_text(self.principal_id, name="principal_id"))
        object.__setattr__(self, "domain_hints", tuple(self.domain_hints))
        if any(not isinstance(domain, str) or not domain.strip() for domain in self.domain_hints):
            raise ValueError("domain_hints must contain non-empty strings")
        for name in ("max_items", "max_excerpt_chars", "max_context_chars"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if not isinstance(self.include_stale, bool):
            raise ValueError("include_stale must be a boolean")
        if self.as_of is not None:
            object.__setattr__(self, "as_of", require_aware_utc(self.as_of, name="as_of"))


@dataclass(frozen=True)
class EvidenceSlice:
    """One bounded, citeable item included in a context bundle."""

    ref: str
    scope_id: str
    domain: str
    title: str
    excerpt: str
    evidence_kind: EvidenceKind
    freshness: Freshness
    source_refs: tuple[str, ...] = ()
    source_revision: int | None = None
    observed_at: datetime | None = None
    confidence: float | None = None
    ranking_reason: str = ""
    claim_state: str | None = None
    task_state: str | None = None
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        for field_name in ("ref", "scope_id", "domain", "title"):
            object.__setattr__(self, field_name, _require_text(getattr(self, field_name), name=field_name))
        if not isinstance(self.excerpt, str):
            raise ValueError("excerpt must be a string")
        object.__setattr__(self, "source_refs", tuple(self.source_refs))
        if any(not isinstance(ref, str) or not ref.strip() for ref in self.source_refs):
            raise ValueError("source_refs must contain non-empty strings")
        if not isinstance(self.evidence_kind, EvidenceKind):
            raise ValueError("evidence_kind must be an EvidenceKind")
        if not isinstance(self.freshness, Freshness):
            raise ValueError("freshness must be a Freshness")
        if self.source_revision is not None and (
            not isinstance(self.source_revision, int) or isinstance(self.source_revision, bool) or self.source_revision < 0
        ):
            raise ValueError("source_revision must be a non-negative integer or None")
        if self.observed_at is not None:
            object.__setattr__(self, "observed_at", require_aware_utc(self.observed_at, name="observed_at"))
        if self.recorded_at is not None:
            object.__setattr__(self, "recorded_at", require_aware_utc(self.recorded_at, name="recorded_at"))
        if self.confidence is not None and (
            not isinstance(self.confidence, (int, float))
            or isinstance(self.confidence, bool)
            or not 0.0 <= self.confidence <= 1.0
        ):
            raise ValueError("confidence must be between 0.0 and 1.0 when supplied")
        if not isinstance(self.ranking_reason, str):
            raise ValueError("ranking_reason must be a string")
        if self.claim_state is not None and self.claim_state not in {
            "observed", "reported", "inferred", "corroborated", "disputed", "stale", "unavailable"
        }:
            raise ValueError("claim_state must be a known belief state")
        if self.task_state is not None and self.task_state not in TASK_STATES:
            raise ValueError("task_state must be a known task state")


@dataclass(frozen=True)
class ContextBundle:
    """A bounded read result suitable for a model or a native source panel."""

    query_id: str
    principal_id: str
    created_at: datetime
    slices: tuple[EvidenceSlice, ...]
    unavailable_domains: tuple[str, ...] = ()
    truncated: bool = False
    filter_policy_version: str = "context-1"
    as_of: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "query_id", _require_text(self.query_id, name="query_id"))
        object.__setattr__(self, "principal_id", _require_text(self.principal_id, name="principal_id"))
        object.__setattr__(self, "created_at", require_aware_utc(self.created_at, name="created_at"))
        if self.as_of is not None:
            object.__setattr__(self, "as_of", require_aware_utc(self.as_of, name="as_of"))
        object.__setattr__(self, "slices", tuple(self.slices))
        object.__setattr__(self, "unavailable_domains", tuple(self.unavailable_domains))
        if any(not isinstance(domain, str) or not domain.strip() for domain in self.unavailable_domains):
            raise ValueError("unavailable_domains must contain non-empty strings")
        if not isinstance(self.truncated, bool):
            raise ValueError("truncated must be a boolean")
        object.__setattr__(self, "filter_policy_version", _require_text(self.filter_policy_version, name="filter_policy_version"))


__all__ = [
    "ContextBundle",
    "ContextRequest",
    "EvidenceKind",
    "EvidenceSlice",
    "Freshness",
]
