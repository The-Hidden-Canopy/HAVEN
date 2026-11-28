"""Offline selected-record tests against the real feature lifecycle."""
import base64
import json

import pytest

from haven.extensions.lifecycle import FeatureContext, FeatureLifecycle, FeatureLifecycleError
from haven.extensions.product_observers import (
    MAX_ARTIFACT_BYTES,
    product_observer_operations,
    product_observer_releases,
)

OWNER = FeatureContext("owner", "personal")
ASK = "haven.ask-ida"
CREW = "haven.crew-observer"
REV = "a" * 40


def encode(value):
    return base64.b64encode(json.dumps(value).encode("utf-8")).decode("ascii")


def raw(value):
    return base64.b64encode(value).decode("ascii")


@pytest.fixture
def host(tmp_path):
    permission = {"allowed": True}
    mgr = FeatureLifecycle(tmp_path / "features.json", releases=product_observer_releases(),
                           service_operations=product_observer_operations(),
                           authorize=lambda p, s, operation: permission["allowed"] and
                           p == OWNER.principal_id and s == OWNER.scope_id)
    for feature in (ASK, CREW):
        mgr.stage(feature, "0.1.0", context=OWNER)
        mgr.install(feature, context=OWNER)
        mgr.enable(feature, context=OWNER)
    yield mgr, permission
    mgr.close()


def inspect(mgr, feature, artifact=None):
    return mgr.run(feature, "inspect", context=OWNER,
                   params={} if artifact is None else {"artifact_b64": artifact})["result"]


def local_model(model_id="qwen2.5-1.5b"):
    return {"id": model_id, "provider": "native_cuda_qwen2", "local_only": True,
            "installed": True, "ready": True, "selectable": True, "loaded": False,
            "weight_size_bytes": 33, "local_path": r"C:\Private\model",
            "tokenizer_path": r"C:\Private\tokenizer", "status_reason": "PRIVATE_REASON",
            "display_name": "PRIVATE_DISPLAY", "credential": "PRIVATE_CREDENTIAL"}


def roster(rows=None, selected="qwen2.5-1.5b"):
    return {"local_only": True, "selected_model_id": selected,
            "models": [local_model()] if rows is None else rows,
            "agent_capabilities": {"PRIVATE_AGENT": "private"}}


def test_no_selected_artifact_is_truthfully_unavailable(host):
    manager, _ = host
    for feature in (ASK, CREW):
        result = inspect(manager, feature)
        assert result["status"] == "unavailable"
        assert result["reason"] == "select_local_json_record"
        assert result["verified"] is False and result["live_connection"] is False


def test_public_cli_about_selected_report_is_not_live(host):
    manager, _ = host
    about = {"schema":"ida-cli-about.v1","product":"IDA_CLI-Public","version":"0.2.1",
             "interface":"command_line","release_status":"not_checked"}
    result = inspect(manager, ASK, encode(about))
    assert result == {"product":"IDA_CLI-Public","status":"reported_snapshot","source":"user_selected_json",
                      "record_kind":"public_cli_about","live_connection":False,"verified":False,
                      "version_reported":"0.2.1","interface":"command_line","release_status":"not_checked"}


@pytest.mark.parametrize("changes", [{"path":"PRIVATE_PATH"},{"version":"PRIVATE_TOKEN"},
    {"release_status":"latest"},{"interface":"shell"},{"product":"Ask IDA CLI"}])
def test_public_cli_about_refuses_unknown_or_untrusted_fields(host, changes):
    manager, _ = host
    about = {"schema":"ida-cli-about.v1","product":"IDA_CLI-Public","version":"0.2.1",
             "interface":"command_line","release_status":"not_checked"}
    with pytest.raises(FeatureLifecycleError) as error:
        inspect(manager, ASK, encode({**about, **changes}))
    assert "PRIVATE" not in str(error.value)


def test_actual_cli_model_list_shape_projects_local_models_only(host):
    manager, _ = host
    data = roster([local_model(), {"id":"openai:hosted", "provider":"openai", "local_only":False,
                                   "credential": "PRIVATE_HOSTED"}])
    data["local_only"] = False
    data["selected_model_id"] = "openai:hosted"
    result = inspect(manager, ASK, encode(data))
    assert result["local_model_count"] == 1 and result["nonlocal_rows_omitted"] == 1
    assert result["selected_locality"] == "not_in_local_roster"
    assert result["selected_local_model_id"] is None
    row = result["models"][0]
    assert row["provider"] == "native_cuda_qwen2"
    assert row["ready_reported"] is True and row["loaded_reported"] is False
    assert not row["selected_in_record"]
    assert "PRIVATE" not in json.dumps(result)
    assert "openai" not in json.dumps(result)


def test_cli_status_uses_top_level_runtime_selection_not_stale_local_cache(host):
    manager, _ = host
    record = {"product":"Ask IDA CLI", "settings":{"token":"PRIVATE_TOKEN"}, "state_db":"PRIVATE_DB",
              "runtime":{"selected_model_id":"openai:hosted",
                         "local_llm": roster(), "agent_capabilities":{"PRIVATE_AGENT":"private"}}}
    result = inspect(manager, ASK, encode(record))
    assert result["record_kind"] == "cli_status_local_llm"
    assert result["selected_local_model_id"] is None
    assert result["models"][0]["selected_in_record"] is False
    assert "PRIVATE" not in json.dumps(result)


def test_local_selected_model_and_unknown_boolean_remain_reported(host):
    manager, _ = host
    row = local_model()
    row["ready"] = 1
    result = inspect(manager, ASK, encode(roster([row])))
    assert result["selected_local_model_id"] == row["id"]
    assert result["models"][0]["selected_in_record"]
    assert result["models"][0]["ready_reported"] is None
    assert result["verified"] is False


def test_unsafe_model_id_or_unrecognized_provider_is_not_echoed(host):
    manager, _ = host
    secret = "sk-fake-private-token"
    row = local_model(secret)
    unknown = {**local_model("unknown-name"), "provider": "PRIVATE_PROVIDER"}
    result = inspect(manager, ASK, encode(roster([row, unknown], selected=secret)))
    assert result["selected_locality"] == "local_identifier_omitted"
    assert result["selected_local_model_id"] is None
    assert result["models"][0]["identifier_omitted"]
    assert result["unrecognized_provider_rows_omitted"] == 1
    assert secret not in json.dumps(result) and "PRIVATE" not in json.dumps(result)


def test_crew_chapter_subtask_lease_and_explicit_build_result(host):
    manager, _ = host
    batch = "batch_" + "b" * 32
    data = [
        {"task_id":"T-01","state":"PARTIAL","title":"PRIVATE_TITLE","objective":"PRIVATE_OBJECTIVE",
         "progress":{"required_closed":1,"required_total":3,"active":2,"blocked":1,"integrated":0,
                     "acceptance_passed":False,"certification_batch":None,"certified_commit":None}},
        {"subtask_id":"T-01-C02","parent_task_id":"T-01","state":"INTEGRATION_BLOCKED","required":True,
         "integrated_commit":None,"consolidation_batch":batch,
         "implementation_claim":{"status":"released","generation":3,"agent_id":"PRIVATE_AGENT"},
         "integration_claim":{"status":"BLOCKED","generation":2,"source_branch":"PRIVATE_BRANCH"},
         "blocker":{"reason":"PRIVATE_BLOCKER","evidence":"PRIVATE_LOG"}},
        {"consolidation_id":"PRIVATE_LEASE","status":"ACTIVE","generation":5,
         "expires_at":"2026-11-25T00:00:00Z","agent_id":"PRIVATE_AGENT"},
        {"scope":"BATCH","name":"CANONICAL_BUILD","passed":False,"commit_ref":REV,
         "generation":5,"created_at":"2026-11-25T00:00:00+00:00","evidence_ref":"PRIVATE_EVIDENCE"},
        {"batch_id":batch,"head_commit":REV,"status":"FAIL","required_checks":"PRIVATE_CHECKS"},
    ]
    result = inspect(manager, CREW, encode({"jsonrpc":"2.0","id":7,"result":data}))
    assert result["record_count"] == 5 and result["verified"] is False
    chapter, subtask, lease, check, report = result["records"]
    assert chapter["progress"]["required_total"] == 3
    assert subtask["implementation_claim"]["state_reported"] == "RELEASED"
    assert subtask["integration_claim"]["state_reported"] == "BLOCKED"
    assert lease["state_reported"] == "ACTIVE"  # reported, not proof of current lease
    assert check["state_reported"] == "FAIL"
    assert check["commit_reported"] == REV and check["created_at_reported"].endswith("+00:00")
    assert report["state_reported"] == "FAIL"
    assert result["reported_counts_by_kind"]["canonical_build_check"] == {"FAIL":1}
    assert "PRIVATE" not in json.dumps(result)


def test_crew_empty_result_is_not_empty_scope_certification(host):
    manager, _ = host
    result = inspect(manager, CREW, encode({"jsonrpc":"2.0","result":[],"id":1}))
    assert result["reported_counts_by_kind"] == {}
    assert result["empty_scope_verified"] is False and result["verified"] is False


@pytest.mark.parametrize("feature,value", [
    (ASK, "not base64"),
    (ASK, raw(b'{"models":[],"models":[],"local_only":true}')),
    (ASK, raw(b'{"models":NaN,"local_only":true}')),
    (CREW, encode({"task_id":"T-01","state":"CREATED_BY_MODEL","secret":"PRIVATE"})),
    (CREW, encode({"jsonrpc":"2.0","id":1,"error":{"message":"PRIVATE"}})),
    pytest.param(CREW, raw(b"x" * (MAX_ARTIFACT_BYTES + 1)), id="oversize"),
])
def test_malformed_or_oversized_record_refused_without_echo(host, feature, value):
    manager, _ = host
    with pytest.raises(FeatureLifecycleError) as caught:
        inspect(manager, feature, value)
    assert caught.value.code == "artifact_invalid"
    assert "PRIVATE" not in str(caught.value)


def test_no_path_url_shell_or_authority_parameters_and_no_other_commands(host):
    manager, _ = host
    for key, value in [("path", "c:/private"), ("url","https://invalid.test"),
                       ("command_line","echo nope"), ("principal_id","wrong")]:
        with pytest.raises(TypeError):
            manager.run(ASK, "inspect", context=OWNER, params={key:value})
    with pytest.raises(FeatureLifecycleError):
        manager.run(ASK, "load", context=OWNER, params={"artifact_b64": encode(roster())})


def test_lifecycle_scope_and_revocation_and_disable(host):
    manager, permission = host
    with pytest.raises(FeatureLifecycleError):
        manager.run(ASK, "inspect", context=FeatureContext("other","other"))
    manager.disable(CREW, context=OWNER)
    with pytest.raises(FeatureLifecycleError):
        inspect(manager, CREW)
    permission["allowed"] = False
    with pytest.raises(FeatureLifecycleError):
        inspect(manager, ASK, encode(roster()))


def test_large_roster_reports_counts_and_truncation(host):
    manager, _ = host
    rows = [local_model(f"model-{idx}") for idx in range(150)]
    result = inspect(manager, ASK, encode(roster(rows, selected=None)))
    assert result["local_model_count"] == 150
    assert result["shown_model_count"] == 128 and result["truncated"] is True
