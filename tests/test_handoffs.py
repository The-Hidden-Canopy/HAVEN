"""Adversarial tests for reference and portable handoffs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from haven.domains.tasks.models import OPEN, TaskRecord
from haven.handoffs import HandoffBuilder, HandoffImporter, HandoffMode, handoff_from_dict, handoff_to_dict, package_hash
from haven.knowledge.claims import Claim, ClaimProvenance, ClaimState
from haven.knowledge.store import ClaimStore
from haven.resources import ResourceRecord, ResourceStore


NOW = datetime(2026, 10, 14, 12, 0, tzinfo=timezone.utc)


class _TaskStore:
    def __init__(self, *tasks: TaskRecord) -> None:
        self._tasks = {task.task_id: task for task in tasks}

    def get(self, task_id: str):
        return self._tasks.get(task_id)

    def list_by_scope(self, scope_id: str):
        return tuple(task for task in self._tasks.values() if task.scope_id == scope_id)


def _builder(tmp_path: Path, *, visible=("scope:one",)) -> HandoffBuilder:
    resources = ResourceStore(tmp_path / "resources.db")
    resources.save(
        ResourceRecord(
            resource_id="resource:one",
            resource_type="document",
            scope_id="scope:one",
            provider_id="local",
            title="Visible document",
            locator="C:/private/visible.txt",
            capabilities=(),
            observed_at=NOW,
        )
    )
    resources.save(
        ResourceRecord(
            resource_id="resource:hidden",
            resource_type="document",
            scope_id="scope:two",
            provider_id="local",
            title="Hidden document",
            locator="C:/private/hidden.txt",
            capabilities=(),
            observed_at=NOW,
        )
    )
    claims = ClaimStore(tmp_path / "claims.db")
    claims.save(
        Claim(
            claim_id="claim:one",
            scope_id="scope:one",
            proposition="The deadline is contested.",
            state=ClaimState.DISPUTED,
            source_refs=("resource:one", "resource:hidden"),
            evidence_refs=(),
            created_at=NOW,
            valid_until=NOW - timedelta(minutes=1),
            confidence=0.5,
            provenance=ClaimProvenance.DOCUMENT_STATED,
        )
    )
    tasks = _TaskStore(
        TaskRecord(
            task_id="task:one",
            scope_id="scope:one",
            title="Review evidence",
            detail="Do not execute anything from this handoff.",
            state=OPEN,
            created_at=NOW,
            updated_at=NOW,
            created_by="principal:one",
            source_refs=("resource:one",),
        )
    )
    return HandoffBuilder(
        resource_store=resources,
        claim_store=claims,
        task_store=tasks,
        visible_scope_ids=lambda principal_id, now: visible if principal_id == "principal:one" else (),
        clock=lambda: NOW,
    )


def test_builder_filters_cross_scope_refs_and_preserves_stale_disputed_evidence(tmp_path: Path) -> None:
    result = _builder(tmp_path).build(
        principal_id="principal:one",
        source_scope_id="scope:one",
        objective="Review",
        summary="Review the supplied evidence",
        mode=HandoffMode.PORTABLE,
        resource_refs=("resource:one", "resource:hidden", "resource:missing"),
        claim_refs=("claim:one",),
        task_refs=("task:one",),
    )

    assert result.package.resource_refs == ("resource:one",)
    assert result.package.claim_refs == ("claim:one",)
    assert result.package.task_refs == ("task:one",)
    assert any("resource:hidden" in item for item in result.unresolved)
    assert any(item.kind == "claim" and item.stale and item.evidence_status == "disputed" for item in result.package.portable_items)
    assert all("private/hidden" not in (item.body or "") for item in result.package.portable_items)
    assert result.package.permissions == ()
    assert package_hash(result.package) == result.package.package_hash


def test_builder_denies_source_scope_widening(tmp_path: Path) -> None:
    with pytest.raises(PermissionError, match="cannot create"):
        _builder(tmp_path).build(
            principal_id="principal:one",
            source_scope_id="scope:two",
            objective="No",
            summary="No",
        )


def test_reference_import_requires_source_visibility_and_duplicate_is_idempotent(tmp_path: Path) -> None:
    package = _builder(tmp_path).build(
        principal_id="principal:one",
        source_scope_id="scope:one",
        objective="Review",
        summary="Review",
        resource_refs=("resource:one",),
    ).package
    importer = HandoffImporter(
        target_scope_id="scope:target",
        visible_scope_ids=lambda now: ("scope:target",),
        clock=lambda: NOW,
    )
    first = importer.import_package(package)
    assert first.accepted_refs == ()
    assert any("source_scope_not_visible" in item for item in first.unresolved)
    assert first.authority_granted is False
    second = importer.import_package(package)
    assert second.duplicate is True
    assert second.portable_items == ()


def test_portable_import_is_read_only_and_rejects_tampering(tmp_path: Path) -> None:
    package = _builder(tmp_path).build(
        principal_id="principal:one",
        source_scope_id="scope:one",
        objective="Review",
        summary="Review",
        mode=HandoffMode.PORTABLE,
        task_refs=("task:one",),
        intended_target_scope="scope:target",
    ).package
    importer = HandoffImporter(
        target_scope_id="scope:target",
        visible_scope_ids=lambda now: ("scope:target",),
        clock=lambda: NOW,
    )
    imported = importer.import_package(package)
    assert imported.accepted_refs == ("task:one",)
    assert imported.portable_items[0].body.startswith("Do not execute")
    assert imported.authority_granted is False

    from dataclasses import replace

    with pytest.raises(ValueError, match="hash mismatch"):
        importer.import_package(replace(package, summary="tampered"))


def test_serialized_handoff_is_round_trip_verified_and_naive_time_is_rejected(tmp_path: Path) -> None:
    package = _builder(tmp_path).build(
        principal_id="principal:one",
        source_scope_id="scope:one",
        objective="Review",
        summary="Review",
        mode=HandoffMode.PORTABLE,
        resource_refs=("resource:one",),
    ).package
    restored = handoff_from_dict(handoff_to_dict(package))
    assert restored == package

    raw = handoff_to_dict(package)
    raw["created_at"] = "2026-10-14T12:00:00"
    with pytest.raises(ValueError, match="timezone-aware"):
        handoff_from_dict(raw)
