"""Host-reviewed offline observers for user-selected product JSON artifacts.

The feature receives bytes from an explicit local picker, never a filename,
path, URL, process, credential, or a live product connection. Results describe
only the selected record. They are not live model availability or authoritative
CREW task/build certification. The raw document is neither stored nor echoed.
"""
from __future__ import annotations

import base64
import binascii
from collections import Counter
from datetime import datetime, timezone
import json
import re
from typing import Any

from .features import FeatureServiceCatalog
from .lifecycle import BundledFeatureRelease, FeatureLifecycleError

MAX_ARTIFACT_BYTES = 384 * 1024
MAX_B64_BYTES = 4 * ((MAX_ARTIFACT_BYTES + 2) // 3)
MAX_RECORDS = 1024
MAX_VISIBLE = 128

_ASK_ID = "haven.ask-ida"
_CREW_ID = "haven.crew-observer"
_ASK_OPERATION = "ask_ida.inspect"
_CREW_OPERATION = "crew_observer.inspect"

# Source-produced provider identifiers, not arbitrary display names or paths.
_LOCAL_PROVIDERS = frozenset({
    "hf_transformers_local", "ida_train_v2_family", "ida_native_omni",
    "ida_lattice_native", "ida_omni_reference", "native_cuda_qwen2",
    "native_cuda_qwen3", "native_cuda_minitron",
})
_MODEL_FLAGS = ("registered", "installed", "ready", "selectable", "active", "loaded",
                "supports_chat", "requires_remote_code")
_CHAPTER_STATES = frozenset({"OPEN", "PARTIAL", "CLOSED"})
_SUBTASK_STATES = frozenset({
    "OPEN", "CLAIMED", "IMPLEMENTATION_BLOCKED", "HANDOFF",
    "INTEGRATION_CLAIMED", "INTEGRATION_BLOCKED", "INTEGRATED",
    "CONSOLIDATION_BLOCKED", "CLOSED",
})
_DISPOSITIONS = frozenset({"COMPLETED", "SUPERSEDED", "DUPLICATE", "CANCELLED"})
_LEASE_STATES = frozenset({"ACTIVE", "RELEASED", "EXPIRED", "REVOKED", "COMPLETED",
                           "PASS", "FAIL", "BLOCKED"})
_BATCH_STATES = frozenset({"RUNNING", "PASS", "FAIL", "INTERRUPTED"})
_ENGINEERING_ID = re.compile(r"[A-Z][A-Z0-9-]{1,95}")
_RECEIPT_ID = re.compile(r"(?:batch|build|check|consolidation|consolidator)_[0-9a-f]{32}")
_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}(?:/[A-Za-z0-9][A-Za-z0-9._-]{0,95})?")
_COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


def _invalid() -> FeatureLifecycleError:
    return FeatureLifecycleError("artifact_invalid", "The selected JSON is not a supported bounded product record.")


def _object_pairs(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(_constant: str) -> None:
    raise ValueError("non-finite JSON number")


def _decode(artifact_b64: str | None) -> Any:
    if artifact_b64 is None or artifact_b64 == "":
        return None
    if not isinstance(artifact_b64, str) or len(artifact_b64) > MAX_B64_BYTES:
        raise _invalid()
    try:
        content = base64.b64decode(artifact_b64, validate=True)
        if not 1 <= len(content) <= MAX_ARTIFACT_BYTES:
            raise ValueError("artifact size")
        result = json.loads(content.decode("utf-8-sig"), object_pairs_hook=_object_pairs,
                            parse_constant=_reject_constant)
        if not isinstance(result, (dict, list)):
            raise ValueError("JSON record required")
        return result
    except (ValueError, TypeError, UnicodeError, binascii.Error, RecursionError):
        # The raw content is never included in a public exception.
        raise _invalid() from None


def _unavailable(product: str) -> dict:
    return {
        "product": product, "status": "unavailable", "reason": "select_local_json_record",
        "source": "user_selected_json", "live_connection": False, "verified": False,
    }


def _reported(product: str, kind: str) -> dict:
    return {"product": product, "status": "reported_snapshot", "source": "user_selected_json",
            "record_kind": kind, "live_connection": False, "verified": False}


def _bounded_int(value: Any) -> int | None:
    return value if type(value) is int and 0 <= value <= 2**63 - 1 else None


def _bool(value: Any) -> bool | None:
    return value if type(value) is bool else None


def _choice(value: Any, choices: frozenset[str]) -> str | None:
    return value if isinstance(value, str) and value in choices else None


def _receipt_id(value: Any) -> str | None:
    return value if isinstance(value, str) and _RECEIPT_ID.fullmatch(value) else None


def _engineering_id(value: Any) -> str | None:
    return value if isinstance(value, str) and _ENGINEERING_ID.fullmatch(value) else None


def _commit(value: Any) -> str | None:
    return value if isinstance(value, str) and _COMMIT.fullmatch(value) else None


def _model_id(value: Any) -> str | None:
    if not isinstance(value, str) or not _MODEL_ID.fullmatch(value) or ".." in value:
        return None
    # Do not mirror obvious credential-like identifiers even in a local view.
    lowered = value.lower()
    if lowered.startswith(("sk-", "hf_", "ghp_", "github_pat_", "bearer", "token", "secret")):
        return None
    return value


def _public_cli_about(payload: dict) -> dict:
    if set(payload) != {"schema", "product", "version", "interface", "release_status"}:
        raise _invalid()
    version = payload.get("version")
    if (payload.get("product") != "IDA_CLI-Public" or
            payload.get("interface") != "command_line" or
            payload.get("release_status") != "not_checked" or
            not isinstance(version, str) or
            not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}", version)):
        raise _invalid()
    result = _reported("IDA_CLI-Public", "public_cli_about")
    result.update({"version_reported": version, "interface": "command_line", "release_status": "not_checked"})
    return result


def _local_model_view(payload: Any) -> dict:
    product = "Ask IDA"
    if not isinstance(payload, dict):
        raise _invalid()
    if payload.get("schema") == "ida-cli-about.v1":
        return _public_cli_about(payload)
    if payload.get("product") == "Ask IDA CLI":
        runtime = payload.get("runtime")
        if not isinstance(runtime, dict) or not isinstance(runtime.get("local_llm"), dict):
            raise _invalid()
        roster = runtime["local_llm"]
        selected = runtime.get("selected_model_id")  # the actual top-level selection
        kind = "cli_status_local_llm"
    else:
        roster = payload
        selected = roster.get("selected_model_id")
        kind = "model_list"
    models = roster.get("models")
    if not isinstance(models, list) or len(models) > MAX_RECORDS:
        raise _invalid()
    if type(roster.get("local_only")) is not bool:
        raise _invalid()
    if selected is not None and not isinstance(selected, str):
        raise _invalid()
    result = _reported(product, kind)
    local_rows = []
    seen = set()
    selected_local_id = None
    omitted_nonlocal = 0
    omitted_unknown_provider = 0
    for model in models:
        if not isinstance(model, dict) or type(model.get("local_only")) is not bool:
            raise _invalid()
        if not model["local_only"]:
            omitted_nonlocal += 1
            continue
        provider = _choice(model.get("provider"), _LOCAL_PROVIDERS)
        if provider is None:
            omitted_unknown_provider += 1
            continue
        raw_id = model.get("id")
        if not isinstance(raw_id, str) or not raw_id or len(raw_id) > 512 or raw_id in seen:
            raise _invalid()
        seen.add(raw_id)
        safe_id = _model_id(raw_id)
        is_selected = raw_id == selected
        if is_selected:
            selected_local_id = safe_id
        row = {"model_id": safe_id, "identifier_omitted": safe_id is None,
               "provider": provider, "local_only": True,
               "selected_in_record": is_selected,
               "weight_size_bytes_reported": _bounded_int(model.get("weight_size_bytes"))}
        for key in _MODEL_FLAGS:
            row[f"{key}_reported"] = _bool(model.get(key))
        local_rows.append(row)
    result.update({
        "models": local_rows[:MAX_VISIBLE],
        "local_model_count": len(local_rows),
        "shown_model_count": min(len(local_rows), MAX_VISIBLE),
        "truncated": len(local_rows) > MAX_VISIBLE,
        "nonlocal_rows_omitted": omitted_nonlocal,
        "unrecognized_provider_rows_omitted": omitted_unknown_provider,
        "selected_local_model_id": selected_local_id,
        "selected_locality": ("local_identifier_reported" if selected_local_id is not None else
                              "local_identifier_omitted" if selected in seen else
                              "no_selection_reported" if selected is None else "not_in_local_roster"),
    })
    return result


def _reported_timestamp(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        return None


def _lease_state(value: Any) -> str | None:
    # Implementation claims use lower-case states, integration/consolidation
    # records use upper-case states in the CREW schema.
    return _choice(value.upper() if isinstance(value, str) else None, _LEASE_STATES)


def _claim_view(value: Any) -> dict | None:
    if not isinstance(value, dict):
        return None
    return {"state_reported": _lease_state(value.get("status")),
            "generation_reported": _bounded_int(value.get("generation")),
            "claimed_at_reported": _reported_timestamp(value.get("claimed_at")),
            "heartbeat_at_reported": _reported_timestamp(value.get("heartbeat_at")),
            "expires_at_reported": _reported_timestamp(value.get("expires_at"))}


def _crew_row(row: dict) -> dict:
    # Project identities and free text, task objectives, dependency content,
    # paths, logs, agent identities, evidence references, and lease tokens are
    # deliberately not included in this local report.
    if "subtask_id" in row:
        subtask = _engineering_id(row["subtask_id"])
        parent = _engineering_id(row.get("parent_task_id"))
        state = _choice(row.get("state"), _SUBTASK_STATES)
        if subtask is None or parent is None or state is None:
            raise _invalid()
        return {
            "kind": "subtask", "subtask_id": subtask, "parent_task_id": parent, "state_reported": state,
            "disposition_reported": _choice(row.get("disposition"), _DISPOSITIONS),
            "required_reported": _bool(row.get("required")),
            "integrated_commit_reported": _commit(row.get("integrated_commit")),
            "consolidation_batch_reported": _receipt_id(row.get("consolidation_batch")),
            "implementation_claim": _claim_view(row.get("implementation_claim")),
            "integration_claim": _claim_view(row.get("integration_claim")),
        }
    if "task_id" in row:
        task = _engineering_id(row["task_id"])
        state = _choice(row.get("state"), _CHAPTER_STATES)
        if task is None or state is None:
            raise _invalid()
        progress = row.get("progress")
        view = {"kind": "chapter", "task_id": task, "state_reported": state,
                "matrix_revision_reported": _bounded_int(row.get("matrix_revision"))}
        if isinstance(progress, dict):
            view["progress"] = {key: _bounded_int(progress.get(key))
                                for key in ("required_closed", "required_total", "active", "blocked", "integrated")}
            view["acceptance_passed_reported"] = _bool(progress.get("acceptance_passed"))
            view["certification_batch_reported"] = _receipt_id(progress.get("certification_batch"))
            view["certified_commit_reported"] = _commit(progress.get("certified_commit"))
        return view
    if "build_id" in row:
        build = _receipt_id(row["build_id"])
        commit = _commit(row.get("target_commit"))
        if build is None or commit is None:
            raise _invalid()
        state = _lease_state(row.get("status"))
        return {"kind": "canonical_build_lease", "target_commit_reported": commit,
                 "state_reported": state, "generation_reported": _bounded_int(row.get("generation")),
                "claimed_at_reported": _reported_timestamp(row.get("claimed_at")),
                "expires_at_reported": _reported_timestamp(row.get("expires_at"))}
    if row.get("scope") == "BATCH" and row.get("name") == "CANONICAL_BUILD":
        passed = row.get("passed")
        commit = _commit(row.get("commit_ref"))
        if commit is None or type(passed) not in (bool, int) or passed not in (0, 1):
            raise _invalid()
        return {"kind": "canonical_build_check", "commit_reported": commit,
                 "state_reported": "PASS" if passed else "FAIL",
                "generation_reported": _bounded_int(row.get("generation")),
                "created_at_reported": _reported_timestamp(row.get("created_at"))}
    if "batch_id" in row:
        batch = _receipt_id(row["batch_id"])
        commit = _commit(row.get("head_commit"))
        state = _choice(row.get("status"), _BATCH_STATES)
        if batch is None or commit is None or state is None:
            raise _invalid()
        return {"kind": "consolidation_batch", "batch_id": batch,
                 "head_commit_reported": commit, "state_reported": state,
                "created_at_reported": _reported_timestamp(row.get("created_at")),
                "completed_at_reported": _reported_timestamp(row.get("completed_at"))}
    if "consolidation_id" in row:
        # Consolidation lease copies show only the recorded state/generation;
        # ACTIVE is not proof that an owner is still alive.
        state = _lease_state(row.get("status"))
        generation = _bounded_int(row.get("generation"))
        if state is None or generation is None:
            raise _invalid()
        return {"kind": "consolidation_lease", "state_reported": state,
                "generation_reported": generation,
                "claimed_at_reported": _reported_timestamp(row.get("claimed_at")),
                "heartbeat_at_reported": _reported_timestamp(row.get("heartbeat_at")),
                "expires_at_reported": _reported_timestamp(row.get("expires_at"))}
    raise _invalid()


def _crew_view(payload: Any) -> dict:
    if isinstance(payload, dict) and payload.get("jsonrpc") == "2.0":
        if "error" in payload or "result" not in payload:
            raise _invalid()
        payload = payload["result"]
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list) or len(payload) > MAX_RECORDS:
        raise _invalid()
    result = _reported("Crew Observer", "selected_records")
    rows = []
    for item in payload:
        if not isinstance(item, dict):
            raise _invalid()
        rows.append(_crew_row(item))
    states: dict[str, Counter] = {}
    for row in rows:
        states.setdefault(row["kind"], Counter())[row["state_reported"] or "unavailable"] += 1
    result.update({"records": rows[:MAX_VISIBLE], "record_count": len(rows),
                   "shown_record_count": min(len(rows), MAX_VISIBLE),
                   "truncated": len(rows) > MAX_VISIBLE,
                   "reported_counts_by_kind": {kind: dict(counts) for kind, counts in states.items()},
                   "empty_scope_verified": False})
    return result


def inspect_ask_ida(*, principal_id: str, scope_id: str, artifact_b64: str | None = None) -> dict:
    """Host operation. Lifecycle revalidates identity/scope before and after."""
    payload = _decode(artifact_b64)
    return _unavailable("Ask IDA") if payload is None else _local_model_view(payload)


def inspect_crew(*, principal_id: str, scope_id: str, artifact_b64: str | None = None) -> dict:
    """Host operation. No CREW RPC or database connection."""
    payload = _decode(artifact_b64)
    return _unavailable("Crew Observer") if payload is None else _crew_view(payload)


class _Observer:
    operation: str

    def attach(self, *, services: FeatureServiceCatalog) -> None:
        self._services = services

    def health(self) -> bool:
        return self._services is not None and self._services.names == (self.operation,)

    def detach(self) -> None:
        self._services = None

    def run(self, command: str, *, artifact_b64: str | None = None) -> dict:
        if command != "inspect":
            raise FeatureLifecycleError("request_invalid", "Only manual record inspection is available.")
        if not self.health():
            raise FeatureLifecycleError("service_unavailable", "The observer is not attached.")
        return self._services.call(self.operation, artifact_b64=artifact_b64)


class AskIdaObserver(_Observer):
    operation = _ASK_OPERATION


class CrewObserver(_Observer):
    operation = _CREW_OPERATION


def product_observer_releases() -> tuple[BundledFeatureRelease, ...]:
    return (
        BundledFeatureRelease(_ASK_ID, "0.1.0", "Ask IDA local model view", AskIdaObserver,
                              (_ASK_OPERATION,), ("inspect",)),
        BundledFeatureRelease(_CREW_ID, "0.1.0", "Crew Observer", CrewObserver,
                              (_CREW_OPERATION,), ("inspect",)),
    )


def product_observer_operations() -> dict:
    return {_ASK_OPERATION: inspect_ask_ida, _CREW_OPERATION: inspect_crew}
