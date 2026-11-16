"""`HandoffPackage`: a portable bundle of context, not "send this chat."

Contract only -- no builder, no importer, no redaction logic yet. A handoff
names *references* (`resource_refs`/`claim_refs`/`decision_refs`/
`task_refs`) rather than embedding every underlying resource, so exporting
one does not mean copying a household's entire file contents into a
package; a future builder decides per-reference whether the recipient
already has access to it (a REFERENCE handoff) or needs the content
exported alongside the package (a PORTABLE handoff) -- that distinction is
a builder-time decision this record does not encode itself, only the
result of it (a self-contained package either way, from the recipient's
point of view).

`unresolved` matters as much as what the package does carry: a handoff
that silently drops what its sender never got to is worse than one that
says so, the same "don't invent what evidence doesn't support" discipline
this repo already applies to a `RuleDraft`'s unresolved parameters.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Mapping

from haven.core.time import require_aware_utc


def _require_text(value: str, *, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


HANDOFF_SCHEMA_VERSION = "haven-handoff-1"


class HandoffMode(str, Enum):
    """Whether the recipient must resolve references or receives redacted evidence."""

    REFERENCE = "reference"
    PORTABLE = "portable"


@dataclass(frozen=True)
class HandoffEvidence:
    """A bounded, redacted evidence item carried by a portable handoff.

    It intentionally has no locator, provider credential, capability, or
    mutation field.  Portable evidence is context for a human or a later
    proposal; it is not an imported domain record.
    """

    kind: str
    ref: str
    scope_id: str
    title: str
    body: str | None = None
    source_refs: tuple[str, ...] = ()
    observed_at: datetime | None = None
    evidence_status: str = "unknown"
    stale: bool = False
    content_hash: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("kind", "ref", "scope_id", "title", "evidence_status"):
            object.__setattr__(self, field_name, _require_text(getattr(self, field_name), name=field_name))
        if self.kind not in {"resource", "claim", "task", "decision"}:
            raise ValueError("unsupported handoff evidence kind")
        if self.body is not None:
            if not isinstance(self.body, str):
                raise ValueError("body must be text or None")
            if len(self.body) > 20_000:
                raise ValueError("body exceeds the handoff evidence limit")
        object.__setattr__(self, "source_refs", tuple(self.source_refs))
        for ref in self.source_refs:
            _require_text(ref, name="source_refs")
        if self.observed_at is not None:
            object.__setattr__(self, "observed_at", require_aware_utc(self.observed_at, name="observed_at"))
        if self.content_hash is not None:
            object.__setattr__(self, "content_hash", _require_text(self.content_hash, name="content_hash"))


@dataclass(frozen=True)
class HandoffPackage:
    schema_version: str
    handoff_id: str
    source_scope_id: str
    objective: str
    summary: str
    created_by: str
    created_at: datetime
    package_hash: str
    intended_target_scope: str | None = None
    resource_refs: tuple[str, ...] = ()
    claim_refs: tuple[str, ...] = ()
    decision_refs: tuple[str, ...] = ()
    task_refs: tuple[str, ...] = ()
    unresolved: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    mode: HandoffMode = HandoffMode.REFERENCE
    portable_items: tuple[HandoffEvidence, ...] = ()

    def __post_init__(self) -> None:
        if self.schema_version != HANDOFF_SCHEMA_VERSION:
            raise ValueError(f"unsupported handoff schema_version: {self.schema_version!r}")
        object.__setattr__(self, "handoff_id", _require_text(self.handoff_id, name="handoff_id"))
        object.__setattr__(self, "source_scope_id", _require_text(self.source_scope_id, name="source_scope_id"))
        object.__setattr__(self, "objective", _require_text(self.objective, name="objective"))
        object.__setattr__(self, "summary", _require_text(self.summary, name="summary"))
        object.__setattr__(self, "created_by", _require_text(self.created_by, name="created_by"))
        object.__setattr__(self, "created_at", require_aware_utc(self.created_at, name="created_at"))
        object.__setattr__(self, "package_hash", _require_text(self.package_hash, name="package_hash"))
        if self.intended_target_scope is not None:
            object.__setattr__(
                self, "intended_target_scope", _require_text(self.intended_target_scope, name="intended_target_scope")
            )
        object.__setattr__(self, "resource_refs", tuple(self.resource_refs))
        object.__setattr__(self, "claim_refs", tuple(self.claim_refs))
        object.__setattr__(self, "decision_refs", tuple(self.decision_refs))
        object.__setattr__(self, "task_refs", tuple(self.task_refs))
        object.__setattr__(self, "unresolved", tuple(self.unresolved))
        object.__setattr__(self, "permissions", tuple(self.permissions))
        for permission in self.permissions:
            _require_text(permission, name="permissions")
        if not isinstance(self.mode, HandoffMode):
            try:
                object.__setattr__(self, "mode", HandoffMode(self.mode))
            except ValueError as exc:
                raise ValueError("mode must be reference or portable") from exc
        object.__setattr__(self, "portable_items", tuple(self.portable_items))
        if any(not isinstance(item, HandoffEvidence) for item in self.portable_items):
            raise ValueError("portable_items must contain HandoffEvidence values")
        if self.mode is HandoffMode.REFERENCE and self.portable_items:
            raise ValueError("reference handoffs cannot carry portable evidence")


def handoff_to_dict(package: HandoffPackage, *, include_hash: bool = True) -> dict:
    """Return the stable, JSON-safe representation used for hashing/export."""

    def evidence_to_dict(item: HandoffEvidence) -> dict:
        return {
            "kind": item.kind,
            "ref": item.ref,
            "scope_id": item.scope_id,
            "title": item.title,
            "body": item.body,
            "source_refs": list(item.source_refs),
            "observed_at": item.observed_at.isoformat() if item.observed_at else None,
            "evidence_status": item.evidence_status,
            "stale": item.stale,
            "content_hash": item.content_hash,
        }

    payload = {
        "schema_version": package.schema_version,
        "handoff_id": package.handoff_id,
        "source_scope_id": package.source_scope_id,
        "objective": package.objective,
        "summary": package.summary,
        "created_by": package.created_by,
        "created_at": package.created_at.isoformat(),
        "package_hash": package.package_hash if include_hash else "",
        "intended_target_scope": package.intended_target_scope,
        "resource_refs": list(package.resource_refs),
        "claim_refs": list(package.claim_refs),
        "decision_refs": list(package.decision_refs),
        "task_refs": list(package.task_refs),
        "unresolved": list(package.unresolved),
        # Kept for schema compatibility, but the importer never treats this
        # field as an authority grant.
        "permissions": list(package.permissions),
        "mode": package.mode.value,
        "portable_items": [evidence_to_dict(item) for item in package.portable_items],
    }
    return payload


def package_hash(package: HandoffPackage) -> str:
    canonical = json.dumps(handoff_to_dict(package, include_hash=False), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def handoff_from_dict(payload: object) -> HandoffPackage:
    """Parse and verify an untrusted serialized handoff payload."""

    if not isinstance(payload, Mapping):
        raise ValueError("handoff payload must be an object")

    def text_tuple(value: object, *, name: str) -> tuple[str, ...]:
        if not isinstance(value, (list, tuple)):
            raise ValueError(f"{name} must be a list")
        result = []
        for item in value:
            result.append(_require_text(item, name=name))
        return tuple(result)

    raw_created_at = payload.get("created_at")
    if not isinstance(raw_created_at, str):
        raise ValueError("created_at must be an ISO datetime string")
    try:
        created_at = require_aware_utc(datetime.fromisoformat(raw_created_at), name="created_at")
    except ValueError as exc:
        raise ValueError("created_at must be a timezone-aware ISO datetime string") from exc

    raw_items = payload.get("portable_items", [])
    if not isinstance(raw_items, (list, tuple)):
        raise ValueError("portable_items must be a list")
    items: list[HandoffEvidence] = []
    for raw in raw_items:
        if not isinstance(raw, Mapping):
            raise ValueError("portable evidence must be an object")
        observed_at = raw.get("observed_at")
        if observed_at is not None:
            if not isinstance(observed_at, str):
                raise ValueError("portable evidence observed_at must be an ISO datetime string")
            try:
                observed_at = require_aware_utc(
                    datetime.fromisoformat(observed_at), name="observed_at"
                )
            except ValueError as exc:
                raise ValueError("portable evidence observed_at must be timezone-aware") from exc
        stale = raw.get("stale", False)
        if not isinstance(stale, bool):
            raise ValueError("portable evidence stale must be a boolean")
        items.append(
            HandoffEvidence(
                kind=raw.get("kind"),
                ref=raw.get("ref"),
                scope_id=raw.get("scope_id"),
                title=raw.get("title"),
                body=raw.get("body"),
                source_refs=text_tuple(raw.get("source_refs", []), name="source_refs"),
                observed_at=observed_at,
                evidence_status=raw.get("evidence_status", "unknown"),
                stale=stale,
                content_hash=raw.get("content_hash"),
            )
        )
    package = HandoffPackage(
        schema_version=payload.get("schema_version"),
        handoff_id=payload.get("handoff_id"),
        source_scope_id=payload.get("source_scope_id"),
        objective=payload.get("objective"),
        summary=payload.get("summary"),
        created_by=payload.get("created_by"),
        created_at=created_at,
        package_hash=payload.get("package_hash"),
        intended_target_scope=payload.get("intended_target_scope"),
        resource_refs=text_tuple(payload.get("resource_refs", []), name="resource_refs"),
        claim_refs=text_tuple(payload.get("claim_refs", []), name="claim_refs"),
        decision_refs=text_tuple(payload.get("decision_refs", []), name="decision_refs"),
        task_refs=text_tuple(payload.get("task_refs", []), name="task_refs"),
        unresolved=text_tuple(payload.get("unresolved", []), name="unresolved"),
        permissions=text_tuple(payload.get("permissions", []), name="permissions"),
        mode=payload.get("mode", HandoffMode.REFERENCE.value),
        portable_items=tuple(items),
    )
    if package_hash(package) != package.package_hash:
        raise ValueError("handoff package hash mismatch")
    return package


__all__ = [
    "HANDOFF_SCHEMA_VERSION",
    "HandoffEvidence",
    "HandoffMode",
    "HandoffPackage",
    "handoff_from_dict",
    "handoff_to_dict",
    "package_hash",
]
