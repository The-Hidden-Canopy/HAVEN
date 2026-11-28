"""Owner-selected local research documents; read-only bounded summaries.

The host supplies an explicit capability via FeatureLifecycle. No path resolution,
file IO, model imports, subprocess, training, downloads, or external relay.
Input is selected JSON bytes carried through the local native IPC boundary.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
from collections import Counter
from typing import Any

from .features import FeatureServiceCatalog
from .lifecycle import BundledFeatureRelease, FeatureLifecycleError

MAX_DOCUMENT_BYTES = 512 * 1024
MAX_DOCUMENTS = 4
MAX_RECORDS = 10000
MAX_EXPERIMENT_ROWS = 128
MAX_INT = (1 << 63) - 1

FOUNDRY_OPERATION = "neural_foundry.inspect"
WEAVE_OPERATION = "neuroweave_inspector.inspect"

_STATES = ("requested", "resolved", "accepted", "observed", "persisted")
_TIERS = frozenset(("SOURCE_ONLY", "UNIT_VERIFIED", "HARDWARE_OBSERVED",
                   "BURN_OBSERVED", "PROMOTION_ELIGIBLE"))
_PRECISIONS = frozenset(("BF16", "bf16", "float32", "FP32", "fp32", "FP16", "fp16",
                        "float16", "int2_delta", "mxfp2", "mxfp4", "mxfp8",
                        "nvfp4", "fp8", "FP8", "e4m3", "e5m2", "none",
                        "mxfp4_e2m1_ue8m0_k32", "mxfp8_e4m3_ue8m0_k32"))
_SOURCE_CLASSES = frozenset(("synthetic", "biological", "imported", "unknown", "hybrid",
                            "abstract", "derived"))
_MECHANISMS = frozenset(("sparse_weighted", "fixed_weight", "attention_logit"))
_DIRECTIONS = frozenset(("input", "output", "modulator", "state", "control"))
_NODE_KINDS = frozenset(("synthetic_population", "synthetic_input", "synthetic_output",
                         "population", "input", "output", "neuron", "readout"))


def _invalid():
    return FeatureLifecycleError("document_invalid", "Selected document is invalid or exceeds inspection limits.")


def _unsupported():
    return FeatureLifecycleError("document_unsupported", "Selected document format is not supported by this inspector.")


def _require(condition: bool):
    if not condition:
        raise _invalid()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _invalid()
        result[key] = value
    return result


def _finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise _invalid()
    return value


def _reject_constant(_):
    raise _invalid()


def _decode_documents(documents):
    if documents is None or documents == []:
        raise FeatureLifecycleError("source_unavailable", "Select one or more local JSON documents to inspect.")
    _require(isinstance(documents, list) and 1 <= len(documents) <= MAX_DOCUMENTS)
    total = 0
    result = []
    for item in documents:
        _require(isinstance(item, dict) and set(item) == {"content_b64"})
        text = item["content_b64"]
        _require(isinstance(text, str) and 0 < len(text) <= 4 * ((MAX_DOCUMENT_BYTES + 2) // 3))
        try:
            raw = base64.b64decode(text, validate=True)
            total += len(raw)
            _require(0 < len(raw) and total <= MAX_DOCUMENT_BYTES)
            value = json.loads(raw.decode("utf-8-sig", errors="strict"), object_pairs_hook=_pairs,
                               parse_constant=_reject_constant, parse_float=_finite_float)
            _require(isinstance(value, dict))
            result.append((value, hashlib.sha256(raw).hexdigest()))
        except (ValueError, UnicodeError, binascii.Error, RecursionError, OverflowError) as exc:
            # Never report raw JSON strings, keys, filenames, paths, or exception text.
            if isinstance(exc, FeatureLifecycleError):
                raise
            raise _invalid() from None
    return result


def _obj(value):
    _require(isinstance(value, dict))
    return value


def _rows(value, maximum=MAX_RECORDS):
    _require(isinstance(value, list) and len(value) <= maximum)
    _require(all(isinstance(item, dict) for item in value))
    return value


def _enum(value, accepted):
    return value if isinstance(value, str) and value in accepted else "other"


def _numbers(value, keys, *, integral=False, nonnegative=True, nullable=False):
    result = {}
    for key in keys:
        if key not in value:
            continue
        number = value[key]
        if number is None and nullable:
            continue
        valid = type(number) is int if integral else type(number) in (int, float)
        _require(valid and abs(number) <= MAX_INT and (not nonnegative or number >= 0))
        result[key] = number
    return result


def _flags(value, keys):
    result = {}
    for key in keys:
        if key in value:
            _require(type(value[key]) is bool)
            result[key] = value[key]
    return result


def _present_string(value):
    return isinstance(value, str) and bool(value)


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def _shape_product(shape):
    _require(isinstance(shape, list) and len(shape) <= 16)
    result = 1
    for dimension in shape:
        _require(type(dimension) is int and 0 <= dimension <= MAX_INT)
        result *= dimension
        _require(result <= MAX_INT)
    return result


def _summary(kind, metrics=None, **details):
    return {"kind": kind, "metrics": metrics or {}, **details}


def _foundry(value):
    schema = value.get("schema")
    if schema == "canopy-foundry-execution-receipt.v1":
        states = _flags(_obj(value.get("states")), _STATES)
        _require(tuple(states) == _STATES)
        checkpoint = _flags(_obj(value.get("checkpoint")), ("model_export_complete", "exact_resume_supported"))
        monotonic = all(not states[later] or states[earlier] for earlier, later in zip(_STATES, _STATES[1:]))
        monotonic = monotonic and (states["persisted"] or not any(checkpoint.values()))
        declared = _numbers(_obj(value.get("observed")), (
            "microsteps", "optimizer_steps", "tokens", "skipped_updates",
            "precision_pack_builds", "precision_pack_reuses", "moe_route_plans", "moe_scheduler_builds",
            "moe_scheduler_reuses", "forward_bytes", "backward_bytes"), integral=True)
        # Do not turn fields into observed work when receipt itself denies observation.
        metrics = declared if states["observed"] and monotonic else {}
        return _summary("execution_receipt", metrics, declared_states=states,
                        declared_checkpoint=checkpoint, state_chain_consistent=monotonic,
                        declared_evidence_tier=_enum(value.get("evidence_tier"), _TIERS),
                        binding_digests_present={key: _digest(value.get(key)) for key in (
                            "request_sha256", "execution_plan_sha256", "execution_profile_fingerprint")},
                        evidence="document_claims_not_verified")
    if schema == "canopy-foundry-execution-plan.v1":
        model = _obj(value.get("model")); device = _obj(value.get("device"))
        precision = _obj(value.get("precision"))
        flags = _flags(value, ("accepted", "runtime_verification_required"))
        _require("accepted" in flags)
        metrics = _numbers(model, ("hidden_size", "intermediate_size", "layers", "heads",
                                   "kv_heads", "vocab_size"), integral=True)
        capabilities = value.get("required_capabilities", [])
        _require(isinstance(capabilities, list) and len(capabilities) <= MAX_RECORDS)
        devices = device.get("devices", [])
        _require(isinstance(devices, list) and len(devices) <= 64
                 and all(type(x) is int and 0 <= x <= MAX_INT for x in devices))
        return _summary("execution_plan", metrics, declared_flags=flags,
                        declared_model_flags=_flags(model, ("moe",)),
                        declared_device_count=len(devices),
                        required_capability_count=len(capabilities),
                        declared_precision={key: _enum(precision.get(key), _PRECISIONS) for key in (
                            "master_storage", "forward_execution", "backward_dx_execution",
                            "gradients", "accumulators", "optimizer_state") if key in precision},
                        evidence="plan_only_not_run")
    if schema == "neural-forge-worker-manifest.v2":
        request = _obj(value.get("request")); policy = _obj(value.get("policy"))
        lineage = _obj(value.get("lineage"))
        return _summary("worker_manifest", _numbers(policy, ("max_steps", "timeout_seconds", "max_concurrency"), integral=True),
                        declared_inputs={name: _present_string(request.get(name)) for name in (
                            "dataset_id", "base_model_id", "checkpoint_id", "training_profile_id", "model_contract_id")},
                        lineage_dataset_present=isinstance(lineage.get("dataset"), dict),
                        evidence="request_only_not_run")
    if schema is not None:
        raise _unsupported()
    if value.get("backend") == "native" and value.get("weights_file") == "model.safetensors" and "tensor_count" in value:
        _require(_present_string(value.get("architecture_contract")))
        metrics = _numbers(value, ("hidden_size", "intermediate_size", "num_layers", "vocab_size",
                                  "heads", "kv_heads", "tensor_count", "total_weight_bytes",
                                  "cumulative_opt_steps"), integral=True)
        _require("tensor_count" in metrics and "total_weight_bytes" in metrics)
        return _summary("native_model_manifest", metrics,
                        declared_dtype=_enum(value.get("weights_dtype"), _PRECISIONS),
                        declared_flags=_flags(value, ("checkpoint_resumable", "model_parallel", "lrss_enabled")),
                        evidence="manifest_only_weights_not_opened")
    if value.get("backend") == "native" and "global_step" in value and "artifact_format" in value:
        _require(_present_string(value.get("artifact_format")))
        metrics = _numbers(value, ("global_step",), integral=True)
        return _summary("native_checkpoint_manifest", metrics,
                        declared_flags=_flags(value, ("promotion_eligible",)),
                        evidence="manifest_only_checkpoint_not_opened")
    if value.get("input_mode") == "request_paths_only" and {"dataset_path", "tokenizer_path"} <= value.keys():
        return _summary("native_input_manifest",
                        declared_inputs={name: _present_string(value[name]) for name in ("dataset_path", "tokenizer_path")},
                        evidence="manifest_only_paths_not_resolved")
    raise _unsupported()


def _identities(rows, key):
    values = []
    for item in rows:
        identity = item.get(key)
        _require(isinstance(identity, str) and 0 < len(identity) <= 256)
        values.append(identity)
    return set(values), len(values) - len(set(values))


def _categories(rows, key, accepted):
    return dict(sorted(Counter(_enum(item.get(key), accepted) for item in rows).items()))


def _graph(value):
    _require(value.get("schema_version") == "1.0" and _present_string(value.get("brain_id")))
    nodes = _rows(value.get("nodes")); edges = _rows(value.get("edges"))
    operators = _rows(value.get("operators")); regions = _rows(value.get("regions"))
    ports = _rows(value.get("ports")); params = _rows(value.get("parameter_groups"))
    state = _rows(value.get("state_groups")); learning = _rows(value.get("learning_rules"))
    extensions = _rows(value.get("extensions"))
    node_ids, node_dupes = _identities(nodes, "node_id")
    _, edge_dupes = _identities(edges, "edge_id")
    operator_ids, op_dupes = _identities(operators, "operator_instance_id")
    _, region_dupes = _identities(regions, "region_id")
    _, port_dupes = _identities(ports, "port_id")
    _require(all(_present_string(row.get("source_node_id")) and _present_string(row.get("target_node_id"))
                 for row in edges))
    dangling_edges = sum(row["source_node_id"] not in node_ids or row["target_node_id"] not in node_ids for row in edges)
    _require(all(_present_string(row.get("operator_instance_id")) for row in nodes))
    dangling_operators = sum(row["operator_instance_id"] not in operator_ids for row in nodes)
    dangling_ports = 0
    for port in ports:
        members = port.get("node_ids")
        _require(isinstance(members, list) and len(members) <= MAX_RECORDS
                 and all(isinstance(member, str) for member in members))
        dangling_ports += sum(member not in node_ids for member in members)
    region_refs = 0
    for region in regions:
        members = region.get("members", [])
        _require(isinstance(members, list) and len(members) <= MAX_RECORDS
                 and all(isinstance(member, str) for member in members))
        region_refs += sum(member not in node_ids for member in members)
    _require(all(type(group.get("trainable")) is bool for group in params))
    parameter_elements = sum(_shape_product(group.get("shape")) for group in params)
    trainable = sum(_shape_product(group["shape"]) for group in params if group.get("trainable") is True)
    _require(parameter_elements <= MAX_INT and trainable <= MAX_INT)
    delayed = 0
    for edge in edges:
        delay = edge.get("delay_steps", 0)
        _require(type(delay) is int and 0 <= delay <= MAX_INT)
        delayed += delay > 0
    metrics = {"nodes": len(nodes), "edges": len(edges), "operators": len(operators),
               "regions": len(regions), "ports": len(ports), "parameter_groups": len(params),
               "state_groups": len(state), "learning_rules": len(learning), "extensions": len(extensions),
               "parameter_elements": parameter_elements, "trainable_elements": trainable,
               "delayed_edges": delayed}
    issues = {"duplicate_node_ids": node_dupes, "duplicate_edge_ids": edge_dupes,
              "duplicate_operator_ids": op_dupes, "duplicate_region_ids": region_dupes,
              "duplicate_port_ids": port_dupes, "edges_with_missing_endpoints": dangling_edges,
              "nodes_with_missing_operator": dangling_operators, "missing_port_references": dangling_ports,
              "missing_region_references": region_refs}
    provenance = _obj(value.get("provenance"))
    return _summary("nwir_graph", metrics, graph_revision=_numbers(value, ("graph_revision",), integral=True).get("graph_revision"),
                    node_kinds=_categories(nodes, "kind", _NODE_KINDS),
                    edge_mechanisms=_categories(edges, "mechanism", _MECHANISMS),
                    port_directions=_categories(ports, "direction", _DIRECTIONS),
                    source_class=_enum(provenance.get("classification"), _SOURCE_CLASSES),
                    structural_checks=issues, checked_references_consistent=not any(issues.values()),
                    evidence="bounded_static_summary_not_runtime_validation")


def _weave(value):
    if value.get("format") == "neuroweave.nwbrain" and value.get("format_version") == 1:
        _require(type(value["format_version"]) is int and _present_string(value.get("brain_id")))
        metrics = _numbers(value, ("graph_revision", "parameter_revision"), integral=True)
        _require(len(metrics) == 2)
        return _summary("nwbrain_manifest", metrics,
                        declared_digest_fields={key: _digest(value.get(key)) for key in (
                            "graph_digest", "parameter_digest", "extension_requirement_digest")},
                        source_class=_enum(value.get("source_class"), _SOURCE_CLASSES),
                        evidence="manifest_only_parameters_not_opened")
    if value.get("schema_version") == "1.0" and "nodes" in value and "edges" in value and "operators" in value:
        return _graph(value)
    if value.get("schema") == "marmoset-interaction-experiment-result-v1":
        rows = _rows(value.get("rows"), MAX_EXPERIMENT_ROWS)
        _require(bool(rows))
        arms = []
        for row in rows:
            after_a = _numbers(_obj(row.get("after_a")), ("accuracy",))
            after_b_a = _numbers(_obj(row.get("after_b_a")), ("accuracy",))
            after_b_b = _numbers(_obj(row.get("after_b_b")), ("accuracy",))
            outcome = _numbers(row, ("heldout_after_a", "heldout_after_b"), nonnegative=True)
            outcome.update(_numbers(row, ("forgetting_a",), nonnegative=False))
            resources = _numbers(_obj(row.get("resources")), ("seconds", "cuda_peak_allocated_bytes", "peak_rss_sampled_bytes"), nullable=True)
            arms.append({"arm": _enum(row.get("arm"), {"none", "selected", "shuffled"}),
                         "seed": _numbers(row, ("seed",), integral=True).get("seed"),
                         "after_a": after_a, "after_b_a": after_b_a, "after_b_b": after_b_b,
                         "outcomes": outcome, "resources": resources})
        # Retain equal-arm aggregate labels, not arbitrary run identifiers.
        # No implied significance, budget equality, or matched sampling.
        arm_summary = {}
        for arm in sorted({row["arm"] for row in arms}):
            selected = [row for row in arms if row["arm"] == arm]
            means = {}
            for group in ("after_a", "after_b_a", "after_b_b", "outcomes", "resources"):
                keys = set.intersection(*(set(row[group]) for row in selected))
                for key in sorted(keys):
                    means[f"{group}.{key}"] = sum(row[group][key] for row in selected) / len(selected)
            arm_summary[arm] = {"rows": len(selected), "reported_means": means}
        return _summary("interaction_experiment", {"rows": len(rows)}, rows=arms,
                        arm_summary=arm_summary,
                        evidence="reported_experiment_not_reproduced")
    if value.get("schema") is not None or value.get("format") is not None:
        raise _unsupported()
    if {"microsteps", "optimizer_updates", "params_finite", "fresh_restore_parity", "configuration", "precision"} <= value.keys():
        configuration = _obj(value["configuration"]); _obj(value["precision"])
        metrics = _numbers(value, ("microsteps", "optimizer_updates", "activation_optimizer_steps",
                                   "cuda_peak_allocated_bytes", "seconds", "routing_drops", "routing_mismatch",
                                   "replay_receipts", "old_rewards_as_new"))
        return _summary("training_check_receipt", metrics,
                        declared_flags=_flags(value, ("params_finite", "fresh_restore_parity")),
                        declared_configuration=_numbers(configuration, ("units", "generated_edges", "ga",
                            "trainable_parameters", "episode_length", "microbatch_episodes"), integral=True),
                        evidence="reported_check_not_reproduced")
    raise _unsupported()


def _compare(summaries):
    result = []
    for first in range(len(summaries)):
        for second in range(first + 1, len(summaries)):
            left, right = summaries[first], summaries[second]
            if left["kind"] != right["kind"]:
                continue
            keys = left["metrics"].keys() & right["metrics"].keys()
            changes = {key: right["metrics"][key] - left["metrics"][key] for key in sorted(keys)}
            if changes:
                comparison = {"reference_document": first + 1, "compared_document": second + 1,
                              "kind": left["kind"], "declared_metric_differences": changes,
                              "comparability": "unverified_same_document_kind_only"}
                if left["kind"] == "interaction_experiment":
                    common_arms = left["arm_summary"].keys() & right["arm_summary"].keys()
                    arm_changes = {}
                    for arm in sorted(common_arms - {"other"}):
                        a = left["arm_summary"][arm]["reported_means"]
                        b = right["arm_summary"][arm]["reported_means"]
                        arm_changes[arm] = {key: b[key] - a[key] for key in sorted(a.keys() & b.keys())}
                    comparison["same_named_arm_mean_differences"] = arm_changes
                result.append(comparison)
    return result


def _inspect(documents, inspector, product):
    summaries = []
    decoded = _decode_documents(documents)
    for index, (value, sha) in enumerate(decoded, 1):
        summary = inspector(value)
        summaries.append({"document": index, "selected_bytes_sha256": sha, **summary})
    result = {"product": product, "status": "inspected", "read_only": True,
              "runtime_verified": False, "selected_document_count": len(summaries),
              "documents": summaries, "comparison": _compare(summaries)}
    if inspector is _weave:
        links = []
        for i, (graph, _) in enumerate(decoded):
            if summaries[i]["kind"] != "nwir_graph":
                continue
            try:
                canonical = json.dumps(graph, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":"), allow_nan=False).encode("utf-8")
            except (UnicodeError, ValueError, RecursionError, TypeError):
                raise _invalid() from None
            graph_hash = hashlib.sha256(canonical).hexdigest()
            for j, (manifest, _) in enumerate(decoded):
                if summaries[j]["kind"] != "nwbrain_manifest":
                    continue
                links.append({"manifest_document": j + 1, "graph_document": i + 1,
                              "canonical_graph_digest_matches": manifest.get("graph_digest") == graph_hash,
                              "graph_revision_matches": manifest.get("graph_revision") == graph.get("graph_revision"),
                              "brain_identity_matches": manifest.get("brain_id") == graph.get("brain_id"),
                              "package_integrity_verified": False})
        result["selected_graph_manifest_links"] = links
    return result


def inspect_foundry(*, principal_id, scope_id, documents=None):
    return _inspect(documents, _foundry, "Neural Foundry")


def inspect_neuroweave(*, principal_id, scope_id, documents=None):
    return _inspect(documents, _weave, "NeuroWeave Inspector")


class _Inspector:
    operation = ""

    def attach(self, *, services: FeatureServiceCatalog):
        self._services = services

    def health(self):
        return self._services is not None and self._services.names == (self.operation,)

    def detach(self):
        self._services = None

    def run(self, command, *, documents=None):
        if command != "inspect":
            raise FeatureLifecycleError("unknown_command", "Read-only inspection is the only supported command.")
        if self._services is None:
            raise FeatureLifecycleError("disabled", "Inspector is disabled.")
        return self._services.call(self.operation, documents=documents)


class NeuralFoundryInspector(_Inspector):
    operation = FOUNDRY_OPERATION


class NeuroWeaveInspector(_Inspector):
    operation = WEAVE_OPERATION


def research_inspector_releases():
    return (
        BundledFeatureRelease("haven.neural-foundry", "0.1.0", "Neural Foundry",
                              NeuralFoundryInspector, (FOUNDRY_OPERATION,), ("inspect",)),
        BundledFeatureRelease("haven.neuroweave-inspector", "0.1.0", "NeuroWeave Inspector",
                              NeuroWeaveInspector, (WEAVE_OPERATION,), ("inspect",)),
    )


def research_inspector_operations():
    return {FOUNDRY_OPERATION: inspect_foundry, WEAVE_OPERATION: inspect_neuroweave}
