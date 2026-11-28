"""Lifecycle integration of explicit local product artifact inspections."""
from __future__ import annotations

import base64
import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path

import pytest

from haven.extensions.financial_planning_features import (
    MAX_ARTIFACT_BYTES, bundle_buildthread_operations, bundle_buildthread_releases,
)
from haven.extensions.lifecycle import FeatureContext, FeatureLifecycle, FeatureLifecycleError

OWNER = FeatureContext("test-owner", "scope-personal")
BUNDLE = "haven.bundle"
BUILDTHREAD = "haven.buildthread"


def encode(data):
    raw = json.dumps(data).encode("utf-8")
    return base64.b64encode(raw).decode("ascii"), hashlib.sha256(raw).hexdigest()


def account(key, currency="USD", amount=100, freshness="fresh", status="active", include=1):
    return {
        "account_id": key, "currency": currency, "current_minor": amount,
        "available_minor": amount-5, "balance_freshness": freshness,
        "balance_observed_at": "2026-01-04T11:00:00Z", "status": status,
        "include_in_net_position": include,
        "display_name": "PRIVATE-ACCOUNT-LABEL", "last_four": "9999",
        "institution_name": "PRIVATE-BANK",
    }


def goal(key, target, reserved, currency="USD"):
    return {"goal_id": key, "name": "PRIVATE-GOAL", "currency": currency,
            "status": "active", "target_minor": target, "current_reserved_minor": reserved,
            "planned_contribution_minor": 20, "protected": 1}


def bundle_snapshot():
    # Native SqliteFinanceStore::snapshot fields, synthetic data; no live account.
    return {
        "schema": "bundle-snapshot-1", "accounts": [
            account("a", amount=125), account("b", amount=900, freshness="unavailable"),
            account("c", amount=-20, freshness="stale"),
            account("d", currency="EUR", amount=50, status="unknown"),
            account("e", amount=1000, include=0),
        ],
        "transactions": [{"description": "PRIVATE-TRANSACTION"}], "balance_observations": [],
        "commitments": [], "budgets": [], "goals": [goal("g1", 100, 120), goal("g2", 300, 40)],
        "receipts": [{"outputs": {"unknown": "PRIVATE-RECEIPT"}}], "import_batches": [],
        "sources": [{"source_id": "PRIVATE-SOURCE"}], "export_blockers": [],
        "event_count": 5, "classification_rules": {},
    }


def buildthread_snapshot(tmp_path):
    # Saved by the actual BuildThread SQLiteThreadStateStore and typed
    # ThreadStateProjection/MutationBranch serializers using synthetic data.
    # The fixture makes HAVEN's own suite independent of sibling installs.
    return json.loads((Path(__file__).parent / "fixtures/buildthread_saved_projection.json").read_text(encoding="utf-8"))


@pytest.fixture
def manager(tmp_path):
    state = {"allowed": True}
    lifecycle = FeatureLifecycle(
        tmp_path / "features.json", releases=bundle_buildthread_releases(),
        authorize=lambda principal, scope, operation: state["allowed"] and
            principal == OWNER.principal_id and scope == OWNER.scope_id,
        service_operations=bundle_buildthread_operations(),
    )
    for feature in (BUNDLE, BUILDTHREAD):
        lifecycle.stage(feature, "0.1.0", context=OWNER)
        lifecycle.install(feature, context=OWNER)
        lifecycle.enable(feature, context=OWNER)
    return lifecycle, state


def inspect(manager, feature, data):
    encoded, digest = encode(data)
    result = manager[0].run(feature, "inspect", context=OWNER, params={"artifact_b64": encoded})["result"]
    assert result["source_sha256"] == digest
    assert result["read_only"] is True and result["authoritative"] is False
    return result


def test_bundle_summary_preserves_currencies_unknowns_and_minor_units(manager):
    result = inspect(manager, BUNDLE, bundle_snapshot())
    rows = {row["currency"]: row for row in result["currencies"]}
    assert set(rows) == {"EUR", "USD"}
    usd, eur = rows["USD"], rows["EUR"]
    assert usd["known_recorded_balance_subtotal_minor"] == 105
    assert usd["known_recorded_available_subtotal_minor"] == 95
    assert usd["included_withheld_account_count"] == 1
    assert usd["recorded_freshness_counts"]["stale"] == 1
    assert usd["active_goal_remaining_minor"] == 260
    assert usd["active_goal_target_minor"] == 400
    assert eur["known_recorded_balance_subtotal_minor"] is None
    assert "PRIVATE-" not in json.dumps(result)
    assert "9999" not in json.dumps(result)


def test_buildthread_actual_projection_and_branch_comparison(manager, tmp_path):
    result = inspect(manager, BUILDTHREAD, buildthread_snapshot(tmp_path))
    assert result["revision"] == 4
    assert result["projection_counts"]["open_unknowns"] == 1
    assert result["branch_status_counts"]["survives"] == 1
    assert result["branches"][0]["normalized_score_dimensions"]["cost"] == "0.4"
    assert result["branches"][0]["normalized_score_dimensions"]["risk"] is None
    assert result["branches"][0]["evidence_class"] == "synthetic"
    assert "PRIVATE-" not in json.dumps(result)
    assert "known_score" not in json.dumps(result)


def test_buildthread_exploration_shape_and_revision_binding(manager, tmp_path):
    raw = buildthread_snapshot(tmp_path)
    data = {"status": "branches_ready", "thread_id": "PRIVATE-THREAD", "revision": 4,
            "branches": raw["branches"], "survivor_count": 1, "eliminated_count": 0,
            "candidate_status": "synthetic", "candidate_source": "PRIVATE-SOURCE",
            "thread_state": raw["projection"], "authoritative": False}
    result = inspect(manager, BUILDTHREAD, data)
    assert result["source_format"] == "mutation_exploration"
    assert result["candidate_evidence_status"] == "synthetic"
    for mutation in ("revision", "parent", "authority", "counts"):
        altered = copy.deepcopy(data)
        if mutation == "revision":
            altered["branches"][0]["base_revision"] = 3
        if mutation == "parent":
            altered["branches"][0]["parent_thread_id"] = "OTHER"
        if mutation == "authority":
            altered["branches"][0]["authoritative"] = True
        if mutation == "counts":
            altered["survivor_count"] = 2
        with pytest.raises(FeatureLifecycleError) as exc:
            inspect(manager, BUILDTHREAD, altered)
        assert exc.value.code == "artifact_invalid"


def test_no_input_and_unsupported_command_fail_closed(manager):
    for feature in (BUNDLE, BUILDTHREAD):
        with pytest.raises(FeatureLifecycleError) as exc:
            manager[0].run(feature, "inspect", context=OWNER)
        assert exc.value.code == "source_unavailable"
        with pytest.raises(FeatureLifecycleError) as exc:
            manager[0].run(feature, "purchase", context=OWNER)
        assert exc.value.code == "unknown_command"
        with pytest.raises(TypeError):
            manager[0].run(feature, "inspect", context=OWNER, params={"path": "local.db"})


def test_shape_size_and_duplicate_keys_are_rejected_without_leaking_payload(manager):
    def invalid(feature, raw):
        encoded = base64.b64encode(raw).decode("ascii")
        with pytest.raises(FeatureLifecycleError) as exc:
            manager[0].run(feature, "inspect", context=OWNER, params={"artifact_b64": encoded})
        assert exc.value.code == "artifact_invalid"
        assert "PRIVATE" not in str(exc.value)

    invalid(BUNDLE, b'{"schema":"bundle-snapshot-1","schema":"PRIVATE"}')
    invalid(BUNDLE, b'{"schema":"PRIVATE","x":NaN}')
    invalid(BUNDLE, b" "*(MAX_ARTIFACT_BYTES+1))
    invalid(BUILDTHREAD, b'{"projection":{"authoritative":true},"branches":[]}')
    data = bundle_snapshot()
    data["accounts"][0]["current_minor"] = 1.5
    invalid(BUNDLE, json.dumps(data).encode("utf-8"))
    data = bundle_snapshot()
    data["accounts"].append(copy.deepcopy(data["accounts"][0]))
    invalid(BUNDLE, json.dumps(data).encode("utf-8"))


def test_authority_remains_with_lifecycle_and_revocation(manager):
    with pytest.raises(FeatureLifecycleError):
        manager[0].run(BUNDLE, "inspect", context=FeatureContext("another-owner", "scope-personal"))
    encoded, _ = encode(bundle_snapshot())
    manager[1]["allowed"] = False
    with pytest.raises(FeatureLifecycleError):
        manager[0].run(BUNDLE, "inspect", context=OWNER, params={"artifact_b64": encoded})
