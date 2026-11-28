"""Read-only BUNDLE and BuildThread Feature Modules.

Only the bytes expressly selected by the user reach these host operations.
There is no path, process, provider, database, write, or network capability
in the feature contract. Inputs are historical, caller-supplied artifacts,
not authenticated live state.
"""
from __future__ import annotations

import base64
import binascii
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, DecimalException
import hashlib
import json
import re
from typing import Any

from .features import FeatureServiceCatalog
from .lifecycle import BundledFeatureRelease, FeatureLifecycleError

MAX_ARTIFACT_BYTES = 384 * 1024
_MAX_ENCODED = 4 * ((MAX_ARTIFACT_BYTES + 2) // 3)
_MAX_ROWS = 2000
_MAX_I64 = (1 << 63) - 1
_BUNDLE_OP = "bundle.inspect"
_BUILDTHREAD_OP = "buildthread.inspect"
_FRESHNESS = ("fresh", "aging", "stale", "unavailable")
_ACCOUNT_STATUS = ("active", "closed", "unavailable", "unknown")
_GOAL_STATUS = ("active", "paused", "completed", "cancelled")
_EVIDENCE = ("structural", "live", "stale", "fallback", "synthetic", "mixed", "unavailable")
_BRANCH_STATUS = ("candidate", "survives", "eliminated")
_BRANCH_KIND = (
    "remove_assumption", "relax_soft_constraint", "substitute_resource",
    "change_geography", "change_timing", "reorder_steps",
)
_DIMENSIONS = (
    "feasibility", "cost", "time", "constraint_satisfaction", "risk",
    "reversibility", "novelty", "preference_fit", "expected_outcome",
)
_BUNDLE_FIELDS = frozenset((
    "schema", "accounts", "transactions", "balance_observations", "commitments",
    "budgets", "goals", "receipts", "import_batches", "sources",
    "export_blockers", "event_count", "classification_rules",
))
_PROJECTION_FIELDS = frozenset((
    "authoritative", "thread_id", "org_id", "revision", "objective",
    "hard_constraints", "soft_constraints", "assumptions", "unknowns", "decisions",
    "candidate_ids", "rejected_paths", "mutation_ids", "outcome_refs", "lesson_refs",
    "lineage", "constraint_graph",
))
_BRANCH_FIELDS = frozenset((
    "id", "parent_thread_id", "base_revision", "kind", "description",
    "changed_entity_ids", "changed_constraint_ids", "removed_assumption_ids",
    "status", "fitness", "elimination_reason", "lineage", "hard_constraints_preserved",
    "authoritative",
))
_EXPLORATION_FIELDS = frozenset((
    "status", "thread_id", "revision", "branches", "survivor_count",
    "eliminated_count", "candidate_status", "candidate_source", "thread_state",
    "authoritative",
))


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("artifact contract rejected")


def _object(value: Any) -> dict:
    _require(type(value) is dict)
    return value


def _rows(value: Any, *, objects: bool = True) -> list:
    _require(type(value) is list and len(value) <= _MAX_ROWS)
    if objects:
        _require(all(type(item) is dict for item in value))
    return value


def _text(value: Any) -> str:
    _require(type(value) is str and 1 <= len(value) <= 2048 and bool(value.strip()))
    return value


def _enum(value: Any, choices: tuple[str, ...]) -> str:
    _require(type(value) is str and value in choices)
    return value


def _integer(value: Any, *, nonnegative: bool = False) -> int:
    _require(type(value) is int and -_MAX_I64 - 1 <= value <= _MAX_I64)
    if nonnegative:
        _require(value >= 0)
    return value


def _currency(value: Any) -> str:
    _require(type(value) is str and re.fullmatch(r"[A-Z]{3}", value) is not None)
    return value


def _unique_rows(rows: list, id_key: str) -> None:
    ids = [_text(row[id_key]) for row in rows]
    _require(len(ids) == len(set(ids)))


def _iso_day(value: Any) -> str:
    parsed = datetime.fromisoformat(_text(value).replace("Z", "+00:00"))
    _require(parsed.tzinfo is not None and parsed.utcoffset() is not None)
    return parsed.astimezone(timezone.utc).date().isoformat()


def _duplicate_checked(pairs: list[tuple[str, Any]]) -> dict:
    result: dict = {}
    for key, value in pairs:
        _require(key not in result)
        result[key] = value
    return result


def _no_constant(_value: str) -> Any:
    raise ValueError("nonfinite value")


def _artifact(encoded: str | None) -> tuple[dict, str]:
    if encoded is None:
        raise FeatureLifecycleError("source_unavailable", "Select a local product JSON artifact to inspect.")
    try:
        _require(type(encoded) is str and 1 <= len(encoded) <= _MAX_ENCODED)
        raw = base64.b64decode(encoded, validate=True)
        _require(0 < len(raw) <= MAX_ARTIFACT_BYTES)
        value = json.loads(
            raw.decode("utf-8-sig"), object_pairs_hook=_duplicate_checked,
            parse_float=Decimal, parse_constant=_no_constant,
        )
        return _object(value), hashlib.sha256(raw).hexdigest()
    except (ValueError, TypeError, RecursionError, UnicodeError, binascii.Error, DecimalException) as exc:
        raise FeatureLifecycleError("artifact_invalid", "The selected artifact is invalid or exceeds the local size limit.") from exc


def _local_result(digest: str, schema: str) -> dict:
    return {
        "source_schema": schema,
        "source_sha256": digest,
        "source_status": "user_selected_unauthenticated_snapshot",
        "authoritative": False,
        "read_only": True,
    }


def _bundle_summary(data: dict) -> dict:
    _require(set(data) == _BUNDLE_FIELDS and data["schema"] == "bundle-snapshot-1")
    accounts = _rows(data["accounts"])
    goals = _rows(data["goals"])
    _unique_rows(accounts, "account_id")
    _unique_rows(goals, "goal_id")
    _integer(data["event_count"], nonnegative=True)
    _object(data["classification_rules"])
    for field in ("transactions", "balance_observations", "commitments", "budgets", "receipts", "import_batches", "sources"):
        _rows(data[field])
    _rows(data["export_blockers"], objects=False)

    def row():
        return {
            "account_count": 0,
            "account_status_counts": {key: 0 for key in _ACCOUNT_STATUS},
            "recorded_freshness_counts": {key: 0 for key in _FRESHNESS},
            "included_known_account_count": 0,
            "included_withheld_account_count": 0,
            "known_recorded_balance_subtotal_minor": 0,
            "known_recorded_available_subtotal_minor": 0,
            "oldest_included_observation_day_utc": None,
            "newest_included_observation_day_utc": None,
            "goal_status_counts": {key: 0 for key in _GOAL_STATUS},
            "active_goal_target_minor": 0,
            "active_goal_reserved_minor": 0,
            "active_goal_remaining_minor": 0,
            "active_goal_planned_contribution_minor": 0,
            "active_protected_goal_count": 0,
        }

    summaries = defaultdict(row)
    for account in accounts:
        summary = summaries[_currency(account["currency"])]
        status = _enum(account["status"], _ACCOUNT_STATUS)
        freshness = _enum(account["balance_freshness"], _FRESHNESS)
        included = _integer(account["include_in_net_position"], nonnegative=True)
        _require(included in (0, 1))
        current = _integer(account["current_minor"])
        available = _integer(account["available_minor"])
        observed = _iso_day(account["balance_observed_at"])
        summary["account_count"] += 1
        summary["account_status_counts"][status] += 1
        summary["recorded_freshness_counts"][freshness] += 1
        if included != 1 or status == "closed":
            continue
        if status != "active" or freshness == "unavailable":
            summary["included_withheld_account_count"] += 1
            continue
        summary["included_known_account_count"] += 1
        summary["known_recorded_balance_subtotal_minor"] += current
        summary["known_recorded_available_subtotal_minor"] += available
        oldest = summary["oldest_included_observation_day_utc"]
        newest = summary["newest_included_observation_day_utc"]
        summary["oldest_included_observation_day_utc"] = min(oldest, observed) if oldest else observed
        summary["newest_included_observation_day_utc"] = max(newest, observed) if newest else observed

    for goal in goals:
        summary = summaries[_currency(goal["currency"])]
        status = _enum(goal["status"], _GOAL_STATUS)
        target = _integer(goal["target_minor"], nonnegative=True)
        reserved = _integer(goal["current_reserved_minor"], nonnegative=True)
        contribution = _integer(goal["planned_contribution_minor"], nonnegative=True)
        protected = _integer(goal["protected"], nonnegative=True)
        _require(protected in (0, 1))
        summary["goal_status_counts"][status] += 1
        if status == "active":
            summary["active_goal_target_minor"] += target
            summary["active_goal_reserved_minor"] += reserved
            summary["active_goal_remaining_minor"] += max(0, target - reserved)
            summary["active_goal_planned_contribution_minor"] += contribution
            summary["active_protected_goal_count"] += protected

    result = []
    for currency, summary in sorted(summaries.items()):
        for key, value in summary.items():
            if key.endswith("_minor"):
                _integer(value)
        if not summary["included_known_account_count"]:
            summary["known_recorded_balance_subtotal_minor"] = None
            summary["known_recorded_available_subtotal_minor"] = None
        result.append({"currency": currency, **summary})
    return {
        "currencies": result,
        "interpretation": (
            "Historical recorded subtotals only, separated by currency. Withheld accounts are not zero. "
            "Recorded freshness is not reassessed against today; inspect the observation dates. "
            "Goal contributions are declared planning amounts, not payments. These are not safe-to-spend, "
            "current balances, net worth, or financial advice."
        ),
    }


def _score(value: Any) -> str | None:
    if value is None:
        return None
    _require(type(value) in (int, Decimal))
    value = Decimal(value)
    _require(value.is_finite() and 0 <= value <= 1)
    # Preserve exact input decimal to avoid binary-float money/score ambiguity.
    # Bound formatting for malicious exponents without expanding exponentials.
    _require(abs(value.as_tuple().exponent) <= 18)
    return format(value, "f")


def _buildthread_summary(data: dict) -> dict:
    if set(data) == {"projection", "branches"}:
        projection = _object(data["projection"])
        source_format = "saved_thread_state"
        evidence = None
    elif set(data) == _EXPLORATION_FIELDS:
        _require(data["authoritative"] is False)
        _enum(data["status"], ("branches_ready", "no_surviving_branches"))
        evidence = _enum(data["candidate_status"], _EVIDENCE)
        projection = _object(data["thread_state"])
        source_format = "mutation_exploration"
    else:
        raise ValueError("unsupported thread-state artifact")
    _require(set(projection) == _PROJECTION_FIELDS and projection["authoritative"] is False)
    revision = _integer(projection["revision"], nonnegative=True)
    thread_id = _text(projection["thread_id"])
    _text(projection["org_id"])
    _text(projection["objective"])
    for field in ("lineage", "constraint_graph"):
        _object(projection[field])
    counts = {}
    for field in ("hard_constraints", "soft_constraints", "candidate_ids", "mutation_ids", "outcome_refs", "lesson_refs"):
        values = _rows(projection[field], objects=False)
        _require(all(type(item) is str for item in values))
        counts[field] = len(values)
    for field in ("assumptions", "decisions", "rejected_paths"):
        counts[field] = len(_rows(projection[field]))
    unknowns = _rows(projection["unknowns"])
    counts["open_unknowns"] = sum(_enum(item["status"], ("open", "resolved")) == "open" for item in unknowns)
    counts["resolved_unknowns"] = len(unknowns) - counts["open_unknowns"]

    branches = _rows(data["branches"])
    _unique_rows(branches, "id")
    comparison = []
    statuses = {key: 0 for key in _BRANCH_STATUS}
    for index, branch in enumerate(branches, start=1):
        _require(set(branch) == _BRANCH_FIELDS and branch["authoritative"] is False)
        _require(branch["parent_thread_id"] == thread_id and _integer(branch["base_revision"], nonnegative=True) == revision)
        kind = _enum(branch["kind"], _BRANCH_KIND)
        status = _enum(branch["status"], _BRANCH_STATUS)
        _require(type(branch["hard_constraints_preserved"]) is bool)
        _require(branch["hard_constraints_preserved"] is (status != "eliminated"))
        fitness = _object(branch["fitness"])
        _require(set(fitness) == set(_DIMENSIONS) | {"known_score", "evidence_class"})
        _require(fitness["feasibility"] is not None and fitness["constraint_satisfaction"] is not None)
        _score(fitness["known_score"])
        statuses[status] += 1
        comparison.append({
            "index": index,
            "kind": kind,
            "status": status,
            "hard_constraints_preserved": branch["hard_constraints_preserved"],
            "evidence_class": _enum(fitness["evidence_class"], _EVIDENCE),
            "normalized_score_dimensions": {key: _score(fitness[key]) for key in _DIMENSIONS},
        })
    if source_format == "mutation_exploration":
        _require(data["thread_id"] == thread_id and _integer(data["revision"], nonnegative=True) == revision)
        _require(_integer(data["survivor_count"], nonnegative=True) == statuses["survives"])
        # The producer counts all non-surviving branches in this field.
        _require(_integer(data["eliminated_count"], nonnegative=True) == len(branches) - statuses["survives"])
        _require((data["status"] == "branches_ready") == (statuses["survives"] > 0))
    return {
        "source_format": source_format,
        "revision": revision,
        "projection_counts": counts,
        "candidate_evidence_status": evidence,
        "branch_status_counts": statuses,
        "branches": comparison,
        "interpretation": (
            "Compare declared revision-bound branches in input order. Scores are normalized 0–1 fitness dimensions, "
            "not prices, probabilities, or guarantees; null means unknown. No composite ranking, live revision "
            "check, candidate selection, graph change, purchase, or other action is performed."
        ),
    }


def _inspect(artifact_b64: str | None, *, schema: str, project) -> dict:
    payload, digest = _artifact(artifact_b64)
    try:
        return {**_local_result(digest, schema), **project(payload)}
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError, DecimalException) as exc:
        raise FeatureLifecycleError("artifact_invalid", "The selected artifact does not satisfy the product's read-only snapshot contract.") from exc


def _bundle_inspect(*, principal_id: str, scope_id: str, artifact_b64: str | None = None) -> dict:
    # The FeatureLifecycle supplies and rechecks principal/scope. They are not
    # forwarded to the projection, included in the output, or persisted here.
    return _inspect(artifact_b64, schema="bundle-snapshot-1", project=_bundle_summary)


def _buildthread_inspect(*, principal_id: str, scope_id: str, artifact_b64: str | None = None) -> dict:
    return _inspect(artifact_b64, schema="buildthread-thread-state-artifact-v1", project=_buildthread_summary)


class _ArtifactInspector:
    operation: str

    def __init__(self):
        self._services: FeatureServiceCatalog | None = None

    def attach(self, *, services: FeatureServiceCatalog) -> None:
        self._services = services

    def health(self) -> bool:
        return self._services is not None and self._services.names == (self.operation,)

    def detach(self) -> None:
        self._services = None

    def run(self, command: str, *, artifact_b64: str | None = None) -> dict:
        if command != "inspect":
            raise FeatureLifecycleError("unknown_command", "Only read-only inspection is supported.")
        if self._services is None:
            raise FeatureLifecycleError("disabled", "Feature is not attached.")
        return self._services.call(self.operation, artifact_b64=artifact_b64)


class BundleFinanceInspector(_ArtifactInspector):
    operation = _BUNDLE_OP


class BuildThreadPlanningInspector(_ArtifactInspector):
    operation = _BUILDTHREAD_OP


def bundle_buildthread_releases() -> tuple[BundledFeatureRelease, ...]:
    return (
        BundledFeatureRelease("haven.bundle", "0.1.0", "BUNDLE finance snapshot", BundleFinanceInspector, (_BUNDLE_OP,), ("inspect",)),
        BundledFeatureRelease("haven.buildthread", "0.1.0", "BuildThread plan comparison", BuildThreadPlanningInspector, (_BUILDTHREAD_OP,), ("inspect",)),
    )


def bundle_buildthread_operations() -> dict:
    return {_BUNDLE_OP: _bundle_inspect, _BUILDTHREAD_OP: _buildthread_inspect}
