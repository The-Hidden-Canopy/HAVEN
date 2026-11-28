"""Read-only service and lifecycle acceptance on synthetic public fixtures."""
from __future__ import annotations

import base64
import hashlib
import json

import pytest

from haven.extensions import FeatureContext, FeatureLifecycle, FeatureLifecycleError
from haven.extensions.research_inspectors import (
    MAX_DOCUMENT_BYTES, FOUNDRY_OPERATION, WEAVE_OPERATION,
    inspect_foundry, inspect_neuroweave, research_inspector_operations,
    research_inspector_releases,
)


def selected(value):
    raw = value if isinstance(value, bytes) else json.dumps(value).encode()
    return {"content_b64": base64.b64encode(raw).decode()}


def inspect(fn, *values):
    return fn(principal_id="owner", scope_id="personal", documents=[selected(x) for x in values])


def plan(hidden=32):
    return {"schema": "canopy-foundry-execution-plan.v1", "accepted": True,
            "runtime_verification_required": True, "device": {"devices": [0]},
            "model": {"architecture_contract": "secret-contract", "hidden_size": hidden, "layers": 2, "moe": False},
            "precision": {"master_storage": "BF16", "forward_execution": "nvfp4", "optimizer_state": "C:/private/password"},
            "required_capabilities": ["local-capability"], "private_path": "C:/private/path", "training_command": "DO NOT EXECUTE"}


def receipt(microsteps=10, observed=True):
    return {"schema": "canopy-foundry-execution-receipt.v1", "run_id": "private",
            "states": {"requested": True, "resolved": True, "accepted": True, "observed": observed, "persisted": observed},
            "checkpoint": {"model_export_complete": observed, "exact_resume_supported": observed},
            "observed": {"microsteps": microsteps, "tokens": microsteps * 64}, "evidence_tier": "HARDWARE_OBSERVED"}


def graph():
    return {"schema_version": "1.0", "brain_id": "private-graph", "graph_revision": 1,
            "nodes": [{"node_id": "n0", "kind": "synthetic_input", "operator_instance_id": "op"},
                      {"node_id": "n1", "kind": "synthetic_output", "operator_instance_id": "op"}],
            "edges": [{"edge_id": "e", "source_node_id": "n0", "target_node_id": "n1",
                       "mechanism": "sparse_weighted", "delay_steps": 1, "fixed_payload": 123.456}],
            "operators": [{"operator_instance_id": "op"}], "regions": [{"region_id": "r", "members": ["n0", "n1"]}],
            "ports": [{"port_id": "input", "direction": "input", "node_ids": ["n0"]}],
            "parameter_groups": [{"group_id": "g", "shape": [2, 3], "trainable": True}],
            "state_groups": [], "learning_rules": [], "extensions": [],
            "provenance": {"classification": "synthetic", "raw_private": "do not render"}}


def test_foundry_plan_and_receipts_comparison_no_authority():
    result = inspect(inspect_foundry, plan(32), plan(64), receipt(10), receipt(15))
    assert result["read_only"] is True and result["runtime_verified"] is False
    assert result["documents"][0]["declared_flags"]["accepted"] is True
    assert result["documents"][0]["evidence"] == "plan_only_not_run"
    assert result["documents"][2]["metrics"]["microsteps"] == 10
    assert result["comparison"][0]["declared_metric_differences"]["hidden_size"] == 32
    assert result["comparison"][1]["declared_metric_differences"]["tokens"] == 320
    emitted = json.dumps(result)
    for private in ("secret-contract", "C:/private/", "training_command", "DO NOT EXECUTE", "run_id", "local-capability"):
        assert private not in emitted


def test_foundry_inconsistent_receipt_does_not_show_declared_as_observed():
    value = receipt()
    value["states"]["resolved"] = False
    result = inspect(inspect_foundry, value)["documents"][0]
    assert result["state_chain_consistent"] is False
    assert result["metrics"] == {}
    assert inspect(inspect_foundry, receipt(observed=False))["documents"][0]["metrics"] == {}


def test_native_manifests_no_path_or_weight_open():
    model = {"backend":"native", "architecture_contract":"private-contract", "weights_file":"model.safetensors",
             "weights_dtype":"BF16", "tensor_count":5,"total_weight_bytes":1024,"hidden_size":16}
    dataset = {"input_mode":"request_paths_only","dataset_path":"C:/private/data","tokenizer_path":"https://private.net/tokenizer"}
    checkpoint = {"backend":"native","global_step":12,"artifact_format":"safetensors","promotion_eligible":False}
    result = inspect(inspect_foundry, model, dataset, checkpoint)
    assert [x["kind"] for x in result["documents"]] == ["native_model_manifest","native_input_manifest","native_checkpoint_manifest"]
    assert result["documents"][0]["metrics"]["total_weight_bytes"] == 1024
    assert result["documents"][1]["declared_inputs"] == {"dataset_path":True,"tokenizer_path":True}
    assert "C:/private/data" not in json.dumps(result) and "private.net" not in json.dumps(result)


def test_worker_manifest_only_summarizes_policy():
    worker = {"schema":"neural-forge-worker-manifest.v2","policy":{"max_steps":20,"timeout_seconds":15},
              "request":{"dataset_id":"private-data","base_model_id":"private-model"},
              "lineage":{"dataset":{"id":"private-data"}}}
    result = inspect(inspect_foundry, worker)["documents"][0]
    assert result["metrics"]["max_steps"] == 20
    assert result["declared_inputs"]["base_model_id"] is True
    assert result["evidence"] == "request_only_not_run"
    assert "private-data" not in json.dumps(result)


def test_graph_structural_counts_and_private_fields():
    result = inspect(inspect_neuroweave, graph())["documents"][0]
    assert result["metrics"]["parameter_elements"] == 6
    assert result["metrics"]["delayed_edges"] == 1
    assert result["edge_mechanisms"] == {"sparse_weighted":1}
    assert result["checked_references_consistent"] is True
    assert result["node_kinds"] == {"synthetic_input":1,"synthetic_output":1}
    for secret in ("private-graph","123.456","do not render","node_id"):
        # duplicate_node_ids is an aggregate count, not a raw node id.
        if secret != "node_id":
            assert secret not in json.dumps(result)
    value = graph()
    value["edges"][0]["target_node_id"] = "private-missing-node"
    value["nodes"].append(dict(value["nodes"][0]))
    output = inspect(inspect_neuroweave, value)["documents"][0]
    assert output["checked_references_consistent"] is False
    assert output["structural_checks"]["duplicate_node_ids"] == 1
    assert output["structural_checks"]["edges_with_missing_endpoints"] == 1
    assert "private-missing-node" not in json.dumps(output)


def test_manifest_and_local_experiment_receipts():
    manifest = {"format":"neuroweave.nwbrain","format_version":1,"brain_id":"private",
                "graph_revision":2,"parameter_revision":3,"source_class":"synthetic","graph_digest":"a"*64}
    experiment = {"schema":"marmoset-interaction-experiment-result-v1","rows":[
        {"arm":"selected","seed":1,"after_a":{"accuracy":.75},"after_b_a":{"accuracy":.5},
         "after_b_b":{"accuracy":.25},"heldout_after_a":.2,"heldout_after_b":.3,"forgetting_a":-.1,
         "resources":{"seconds":1.2,"cuda_peak_allocated_bytes":None},"checkpoint":"C:/private.ckpt"}]}
    output = inspect(inspect_neuroweave, manifest, experiment)
    assert output["documents"][0]["declared_digest_fields"]["graph_digest"] is True
    assert output["documents"][1]["rows"][0]["outcomes"]["forgetting_a"] == -.1
    assert output["documents"][1]["rows"][0]["after_a"]["accuracy"] == .75
    assert "C:/private" not in json.dumps(output)
    assert output["comparison"] == []
    assert "cuda_peak_allocated_bytes" not in output["documents"][1]["rows"][0]["resources"]


@pytest.mark.parametrize("malformed", [
    b'{"secret":"hidden","secret":"hidden"}',
    b'{"schema":"nonfinite","value":NaN}',
    b'{"schema":"nonfinite","value":1e999}',
    b'\xff',
    b'[' * 1000 + b']' * 1000,
    b'{}' + b' ' * MAX_DOCUMENT_BYTES,
], ids=['duplicate','nan','overflow','bad-utf8','nesting','too-large'])
def test_invalid_documents_fail_closed_without_private_errors(malformed):
    with pytest.raises(FeatureLifecycleError) as exc:
        inspect(inspect_foundry, malformed)
    assert exc.value.code == "document_invalid"
    assert "hidden" not in str(exc.value)


def test_selection_limit_missing_and_unsupported():
    with pytest.raises(FeatureLifecycleError, match="Select") as exc:
        inspect_foundry(principal_id="owner",scope_id="personal")
    assert exc.value.code == "source_unavailable"
    with pytest.raises(FeatureLifecycleError) as exc:
        inspect(inspect_foundry, graph())
    assert exc.value.code == "document_unsupported"
    with pytest.raises(FeatureLifecycleError) as exc:
        inspect_foundry(principal_id="owner",scope_id="personal",documents=[selected(plan())]*5)
    assert exc.value.code == "document_invalid"
    with pytest.raises(FeatureLifecycleError) as exc:
        inspect_foundry(principal_id="owner",scope_id="personal",documents=[{"path":"C:/private.json"}])
    assert exc.value.code == "document_invalid"


def test_lifecycle_disabled_revoked_foreign_scope_and_exact_operation(tmp_path):
    permission = {"allowed": True}
    context = FeatureContext("owner", "personal")
    def authorize(principal, scope, operation):
        return permission["allowed"] and principal == "owner" and scope == "personal" and operation in {
            "features.list", "features.status", "features.install", "features.enable", "features.disable",
            "features.run", "features.uninstall", FOUNDRY_OPERATION, WEAVE_OPERATION}
    lifecycle = FeatureLifecycle(tmp_path/"features.json", releases=research_inspector_releases(),
                                 authorize=authorize, service_operations=research_inspector_operations())
    assert [x["feature_id"] for x in lifecycle.catalog(context)["features"]] == ["haven.neural-foundry","haven.neuroweave-inspector"]
    for fid, doc in (("haven.neural-foundry",plan()),("haven.neuroweave-inspector",graph())):
        lifecycle.stage(fid,"0.1.0",context=context)
        lifecycle.install(fid,context=context)
        with pytest.raises(FeatureLifecycleError):
            lifecycle.run(fid,"inspect",context=context,params={"documents":[selected(doc)]})
        lifecycle.enable(fid,context=context)
        result = lifecycle.run(fid,"inspect",context=context,params={"documents":[selected(doc)]})
        assert result["result"]["status"] == "inspected"
        with pytest.raises(FeatureLifecycleError):
            lifecycle.run(fid,"train",context=context,params={})
        with pytest.raises(FeatureLifecycleError):
            lifecycle.run(fid,"inspect",context=FeatureContext("other","personal"),params={"documents":[selected(doc)]})
    permission["allowed"] = False
    with pytest.raises(FeatureLifecycleError):
        lifecycle.run("haven.neural-foundry","inspect",context=context,params={"documents":[selected(plan())]})
    lifecycle.close()
    state = (tmp_path/"features.json").read_text()
    assert "secret-contract" not in state and "private-graph" not in state and "content_b64" not in state


def test_unsupported_extra_parameters_cannot_widen_scope(tmp_path):
    release = research_inspector_releases()[0]
    module = release.factory()
    from haven.extensions.features import FeatureServiceCatalog
    module.attach(services=FeatureServiceCatalog(research_inspector_operations()))
    assert module.health() is False  # only one exact capability allowed
    module.attach(services=FeatureServiceCatalog({FOUNDRY_OPERATION: lambda **kw: True}))
    assert module.health() is True
    with pytest.raises(TypeError):
        module.run("inspect", path="C:/private")
    module.detach()
    with pytest.raises(FeatureLifecycleError):
        module.run("inspect", documents=[])

def test_selected_graph_manifest_link_specific_not_complete_package():
    value = graph()
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    manifest = {"format":"neuroweave.nwbrain","format_version":1,
                "brain_id":value["brain_id"],"graph_revision":1,"parameter_revision":1,
                "graph_digest":hashlib.sha256(canonical).hexdigest()}
    links = inspect(inspect_neuroweave, manifest, value)["selected_graph_manifest_links"]
    assert links == [{"manifest_document":1,"graph_document":2,"canonical_graph_digest_matches":True,
                      "graph_revision_matches":True,"brain_identity_matches":True,"package_integrity_verified":False}]
    value["graph_revision"] = 2
    links = inspect(inspect_neuroweave, manifest, value)["selected_graph_manifest_links"]
    assert links[0]["canonical_graph_digest_matches"] is False
    assert links[0]["graph_revision_matches"] is False


def test_same_named_arm_means_are_declared_comparisons_not_winners():
    def experiment(score):
        return {"schema":"marmoset-interaction-experiment-result-v1","rows":[
            {"arm":"selected","seed":1,"after_a":{"accuracy":score},"after_b_a":{"accuracy":.5},
             "after_b_b":{"accuracy":.5},"heldout_after_a":score,"heldout_after_b":.5,
             "forgetting_a":.1,"resources":{"seconds":1}}]}
    output = inspect(inspect_neuroweave, experiment(.5), experiment(.75))
    assert output["documents"][0]["arm_summary"]["selected"]["reported_means"]["after_a.accuracy"] == .5
    compare = output["comparison"][0]
    assert compare["same_named_arm_mean_differences"]["selected"]["after_a.accuracy"] == .25
    assert compare["comparability"] == "unverified_same_document_kind_only"


def test_native_wire_budget_and_empty_source():
    from haven.ipc.protocol import encode_frame, request_message, MAX_FRAME_BYTES
    source = b'{}' + b' ' * (MAX_DOCUMENT_BYTES - 2)
    args = {"action":"run","feature_id":"haven.neural-foundry","command":"inspect",
            "parameters":{"documents":[selected(source)]}}
    assert len(encode_frame(request_message("id","features.action",args))) <= MAX_FRAME_BYTES
    with pytest.raises(FeatureLifecycleError) as exc:
        inspect_foundry(principal_id="owner",scope_id="personal",documents=[])
    assert exc.value.code == "source_unavailable"
