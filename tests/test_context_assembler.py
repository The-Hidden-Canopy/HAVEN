from datetime import datetime, timedelta, timezone

import pytest

from haven.context import (
    ContextAssembler,
    ContextAssemblyError,
    ContextRequest,
    EvidenceKind,
    Freshness,
)
from haven.core.domain import Principal, RoleTier
from haven.domains.projects.models import ProjectRecord
from haven.domains.projects.store import ProjectStore
from haven.domains.tasks.models import OPEN, TaskRecord
from haven.domains.tasks.store import TaskStore
from haven.knowledge.claims import Claim, ClaimProvenance, ClaimState
from haven.knowledge.store import ClaimStore
from haven.resources import ResourceRecord, ResourceStore


NOW = datetime(2026, 10, 14, 12, 0, tzinfo=timezone.utc)


class _Identity:
    principal_id = "principal:owner"

    def __init__(self, *, visible=("scope:visible",)):
        self._visible = tuple(visible)
        self._principal = Principal(
            actor_id=self.principal_id,
            household_id="household:test",
            role_tier=RoleTier.OWNER,
        )

    def current_principal(self):
        return self._principal

    def visible_scope_ids(self, *, now=None):
        return self._visible


def _resource(resource_id, scope_id, title, *, stale=False, observed_at=NOW):
    return ResourceRecord(
        resource_id=resource_id,
        resource_type="document",
        scope_id=scope_id,
        provider_id="fixture",
        title=title,
        locator=f"file:{resource_id}",
        capabilities=("read",),
        observed_at=observed_at,
        stale=stale,
    )


def _assembler(tmp_path, *, identity=None, search=None):
    resources = ResourceStore(tmp_path / "resources.db")
    projects = ProjectStore(tmp_path / "projects.db")
    tasks = TaskStore(tmp_path / "tasks.db")
    claims = ClaimStore(tmp_path / "claims.db")
    return (
        ContextAssembler(
            identity=identity or _Identity(),
            resources=resources,
            projects=projects,
            tasks=tasks,
            claims=claims,
            search=search,
            clock=lambda: NOW,
        ),
        resources,
        projects,
        tasks,
        claims,
    )


def test_context_derives_scope_from_identity_and_never_accepts_hidden_scope(tmp_path):
    assembler, resources, *_ = _assembler(tmp_path)
    resources.save(_resource("file:visible", "scope:visible", "Visible proposal"))
    resources.save(_resource("file:hidden", "scope:hidden", "Visible proposal"))

    bundle = assembler.assemble(ContextRequest(query="proposal", domain_hints=("resources",)))

    assert [item.ref for item in bundle.slices] == ["file:visible"]
    assert all(item.scope_id == "scope:visible" for item in bundle.slices)


def test_context_rejects_a_different_principal_before_reading_stores(tmp_path):
    assembler, resources, *_ = _assembler(tmp_path)
    resources.save(_resource("file:visible", "scope:visible", "proposal"))

    with pytest.raises(ContextAssemblyError, match="authenticated local principal"):
        assembler.assemble(ContextRequest(query="proposal", principal_id="principal:other"))


def test_stale_resource_is_excluded_by_default_but_explicitly_labeled_when_requested(tmp_path):
    assembler, resources, *_ = _assembler(tmp_path)
    resources.save(_resource("file:old", "scope:visible", "old proposal", stale=True))

    assert assembler.assemble(ContextRequest(query="proposal")).slices == ()
    bundle = assembler.assemble(ContextRequest(query="proposal", include_stale=True))
    assert len(bundle.slices) == 1
    assert bundle.slices[0].freshness is Freshness.STALE
    assert bundle.slices[0].confidence is None


def test_disputed_claim_keeps_claim_kind_and_source_provenance(tmp_path):
    assembler, resources, _, _, claims = _assembler(tmp_path)
    resources.save(_resource("file:claim-source", "scope:visible", "review notes"))
    claims.save(
        Claim(
            claim_id="claim:deadline",
            scope_id="scope:visible",
            proposition="Proposal deadline is Friday",
            state=ClaimState.DISPUTED,
            source_refs=("file:claim-source",),
            evidence_refs=(),
            created_at=NOW,
            confidence=0.4,
            provenance=ClaimProvenance.DOCUMENT_STATED,
        )
    )

    bundle = assembler.assemble(ContextRequest(query="deadline", domain_hints=("claims",)))

    assert len(bundle.slices) == 1
    item = bundle.slices[0]
    assert item.evidence_kind is EvidenceKind.ADMITTED_CLAIM
    assert item.confidence == 0.4
    assert item.source_refs == ("file:claim-source",)
    assert "disputed" in item.ranking_reason


def test_context_includes_projects_and_tasks_with_revision_evidence(tmp_path):
    assembler, _, projects, tasks, _ = _assembler(tmp_path)
    projects.save(
        ProjectRecord(
            project_id="project:proposal",
            scope_id="scope:visible",
            title="Proposal delivery",
            description="Prepare the Friday review",
            status="active",
            created_at=NOW - timedelta(days=2),
            updated_at=NOW,
            owner_principal_id="principal:owner",
            revision=3,
        )
    )
    tasks.save(
        TaskRecord(
            task_id="task:attachments",
            scope_id="scope:visible",
            title="Verify proposal attachments",
            detail="Check the final PDF before Friday",
            state=OPEN,
            created_at=NOW - timedelta(days=1),
            updated_at=NOW,
            created_by="principal:owner",
            revision=4,
            project_id="project:proposal",
        )
    )

    bundle = assembler.assemble(ContextRequest(query="Friday", domain_hints=("projects", "tasks")))
    by_domain = {item.domain: item for item in bundle.slices}
    assert by_domain["projects"].source_revision == 3
    assert by_domain["tasks"].source_revision == 4


def test_unknown_domain_is_named_unavailable_and_budget_is_explicit(tmp_path):
    assembler, resources, *_ = _assembler(tmp_path)
    for index in range(3):
        resources.save(_resource(f"file:{index}", "scope:visible", f"proposal {index}"))

    bundle = assembler.assemble(
        ContextRequest(
            query="proposal",
            domain_hints=("resources", "communications"),
            max_items=1,
            max_context_chars=1_000,
        )
    )

    assert bundle.unavailable_domains == ("communications",)
    assert len(bundle.slices) == 1
    assert bundle.truncated is True


def test_naive_as_of_is_rejected(tmp_path):
    assembler, *_ = _assembler(tmp_path)
    with pytest.raises(ValueError, match="timezone-aware"):
        assembler.assemble(ContextRequest(query="proposal", as_of=datetime(2026, 10, 14, 12, 0)))


def test_empty_membership_never_falls_back_to_all_scopes(tmp_path):
    assembler, resources, *_ = _assembler(tmp_path, identity=_Identity(visible=()))
    resources.save(_resource("file:hidden", "scope:hidden", "proposal"))

    bundle = assembler.assemble(ContextRequest(query="proposal"))

    assert bundle.slices == ()
    assert set(bundle.unavailable_domains) == {"projects", "tasks", "resources", "claims"}


def test_search_hit_record_is_rechecked_against_current_scope_and_staleness(tmp_path):
    # A prior search projection need not match the record that exists at read
    # time. Retrieval cannot grant scope authority or silently admit stale state.
    from types import SimpleNamespace
    class EarlierSearch:
        def search(self, query):
            return [
                SimpleNamespace(resource_id=key, score=1.0, reason="earlier projection")
                for key in ("file:visible", "file:hidden", "file:stale")
            ]
    assembler, resources, *_ = _assembler(tmp_path, search=EarlierSearch())
    resources.save(_resource("file:visible", "scope:visible", "proposal"))
    resources.save(_resource("file:hidden", "scope:hidden", "proposal"))
    resources.save(_resource("file:stale", "scope:visible", "proposal", stale=True))
    bundle = assembler.assemble(ContextRequest(query="proposal", domain_hints=("resources",)))
    assert [item.ref for item in bundle.slices] == ["file:visible"]
