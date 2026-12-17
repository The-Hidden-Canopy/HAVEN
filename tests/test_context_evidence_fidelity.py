"""Context evidence retains uncertainty, source status and task intent."""
from datetime import datetime, timedelta, timezone

import pytest

from haven.context import ContextAssembler, ContextRequest, Freshness
from haven.core.domain import Principal, RoleTier
from haven.domains.tasks import TaskRecord, TaskStore
from haven.knowledge import Claim, ClaimProvenance, ClaimState
from haven.knowledge.store import ClaimStore
from haven.resources import ResourceRecord, ResourceStore


NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
SCOPE = "scope:synthetic"


class Identity:
    def current_principal(self):
        return Principal(actor_id="synthetic-owner", household_id="synthetic-house", role_tier=RoleTier.OWNER)

    def visible_scope_ids(self, *, now=None):
        return (SCOPE,)


@pytest.fixture
def context(tmp_path):
    resources = ResourceStore(tmp_path / "resources.db")
    claims = ClaimStore(tmp_path / "claims.db")
    tasks = TaskStore(tmp_path / "tasks.db")
    assembler = ContextAssembler(identity=Identity(), resources=resources, claims=claims, tasks=tasks,
                                 clock=lambda: NOW)
    return assembler, resources, claims, tasks


def resource(identifier, observed_at, *, stale=False):
    return ResourceRecord(resource_id=identifier, resource_type="document", scope_id=SCOPE,
                          provider_id="synthetic", title="Synthetic source", locator=None,
                          capabilities=(), observed_at=observed_at, stale=stale)


def test_future_source_and_requested_time_remain_distinct_from_current_observation(context):
    assembler, resources, _, _ = context
    resources.save(resource("doc:future", NOW + timedelta(hours=1)))
    requested_time = NOW + timedelta(days=1)
    bundle = assembler.assemble(ContextRequest(query="Synthetic source", domain_hints=("resources",),
                                               as_of=requested_time))
    assert bundle.created_at == NOW and bundle.as_of == requested_time
    assert len(bundle.slices) == 1
    assert bundle.slices[0].freshness is Freshness.UNKNOWN
    assert bundle.slices[0].observed_at == NOW + timedelta(hours=1)
    assert bundle.slices[0].confidence is None


def test_disputed_claim_preserves_sources_and_marks_stale_source_uncertainty(context):
    assembler, resources, claims, _ = context
    resources.save(resource("doc:current", NOW))
    resources.save(resource("doc:stale", NOW - timedelta(days=1), stale=True))
    claims.save(Claim(claim_id="claim:synthetic", scope_id=SCOPE, proposition="Synthetic disagreement",
                      state=ClaimState.DISPUTED, source_refs=("doc:current", "doc:stale"), evidence_refs=(),
                      created_at=NOW, provenance=ClaimProvenance.USER_REPORTED, confidence=0.4))
    item = assembler.assemble(ContextRequest(query="disagreement", domain_hints=("claims",))).slices[0]
    assert item.claim_state == "disputed" and item.source_refs == ("doc:current", "doc:stale")
    assert item.freshness is Freshness.UNKNOWN and item.confidence == 0.4
    assert item.observed_at is None and item.recorded_at == NOW


def test_task_lifecycle_state_is_structured_not_hidden_in_detail(context):
    assembler, _, _, tasks = context
    tasks.save(TaskRecord(task_id="task:synthetic", scope_id=SCOPE, title="Synthetic proposal",
                          detail="Requires review", state="proposed", created_at=NOW,
                          updated_at=NOW, created_by="synthetic-author"))
    item = assembler.assemble(ContextRequest(query="proposal", domain_hints=("tasks",))).slices[0]
    assert item.task_state == "proposed" and item.excerpt == "Requires review"
    assert item.confidence is None and item.recorded_at == NOW
