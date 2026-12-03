"""Exact trusted registry and owner-only real local dispatch."""
import base64
import re
from pathlib import Path

from haven.extensions.reviewed_artifacts import (
    REVIEWED_ARTIFACT_OPERATIONS, reviewed_artifact_features,
)
from test_local_workflows import boot, ipc, owner
from test_artifact_preview_features import manifest, carto, wire, b64
from test_research_inspectors import selected, plan, graph
from test_product_observers import roster, encode as observer_encode
from test_financial_planning_features import bundle_snapshot, buildthread_snapshot, encode as planning_encode

EXPECTED = {
    "haven.bundle": "bundle.inspect",
    "haven.buildthread": "buildthread.inspect",
    "haven.strata": "strata.inspect",
    "haven.creator": "creator.inspect",
    "haven.neural-foundry": "neural_foundry.inspect",
    "haven.neuroweave-inspector": "neuroweave_inspector.inspect",
    "haven.ask-ida": "ask_ida.inspect",
    "haven.crew-observer": "crew_observer.inspect",
}


def test_exact_reviewed_registry():
    releases, callbacks = reviewed_artifact_features()
    assert len(releases) == 8
    assert {r.feature_id: r.operations[0] for r in releases} == EXPECTED
    assert all(r.commands == ("inspect",) for r in releases)
    assert set(callbacks) == REVIEWED_ARTIFACT_OPERATIONS == set(EXPECTED.values())


def test_reviewed_plugins_compose_with_inspectors_and_invalid_selection_fails_closed(tmp_path):
    from test_reviewed_local_plugins import ghost

    with boot(tmp_path) as server:
        owner(server)
        server.reviewed_local_plugins = (ghost(),)
        server._bind_local_workflows(tmp_path)
        features = server.local_workflows.feature_catalog({})["features"]
        ids = {feature["feature_id"] for feature in features}
        assert set(EXPECTED) <= ids
        assert "haven.ghost-teacher" in ids

        # A malformed host selection must neither activate a private broker nor
        # remove the independently reviewed artifact inspectors.
        server.reviewed_local_plugins = ("unreviewed",)
        server.traceglass_broker = object()
        server._bind_local_workflows(tmp_path)
        features = server.local_workflows.feature_catalog({})["features"]
        ids = {feature["feature_id"] for feature in features}
        assert set(EXPECTED) <= ids
        assert "haven.ghost-teacher" not in ids and "traceglass" not in ids
        assert server.local_workflows._traceglass_routes is None


def test_reviewed_feature_real_ipc_owner_lifecycle_and_no_raw_receipts(tmp_path):
    with boot(tmp_path) as server:
        dispatcher = server.build_ipc_dispatcher()
        def invoke(feature_id, action="run", **params):
            return ipc(dispatcher, "features.action", action=action, feature_id=feature_id,
                       version="0.1.0", command="inspect", **params)
        for feature_id in EXPECTED:
            assert not invoke(feature_id, "stage")["ok"]
        owner(server)
        catalog = ipc(dispatcher, "features.list")["features"]
        reviewed = {r["feature_id"]: r["operations"][0]
                    for r in catalog if r["feature_id"] in EXPECTED}
        assert reviewed == EXPECTED
        assert any(r["feature_id"] == "haven.decision-context" for r in catalog)
        valid_parameters = {
            "haven.bundle": {"artifact_b64": planning_encode(bundle_snapshot())[0]},
            "haven.buildthread": {"artifact_b64": planning_encode(buildthread_snapshot(tmp_path))[0]},
            "haven.strata": {"kind": "strata-manifest", "artifact_b64": wire(manifest())},
            "haven.creator": {"kind": "cartographer-project", "artifact_b64": b64(carto())},
            "haven.neural-foundry": {"documents": [selected(plan())]},
            "haven.neuroweave-inspector": {"documents": [selected(graph())]},
            "haven.ask-ida": {"artifact_b64": observer_encode(roster())},
            "haven.crew-observer": {"artifact_b64": observer_encode({"task_id": "T-01", "state": "PARTIAL",
                "progress": {"required_closed": 1, "required_total": 2}})},
        }
        encoded = base64.b64encode(b'{"unexpected":"synthetic-never-record-this"}').decode()
        for feature_id, operation in EXPECTED.items():
            assert invoke(feature_id, "stage")["ok"]
            assert invoke(feature_id, "install")["ok"]
            assert invoke(feature_id, "enable")["ok"]
            if feature_id in valid_parameters:
                checked = invoke(feature_id, parameters=valid_parameters[feature_id])
                assert checked["ok"], (feature_id, checked)
                result = checked["result"]
                if feature_id in {"haven.strata", "haven.creator"}:
                    assert result["local_read_only"] is True
                elif feature_id in {"haven.ask-ida", "haven.crew-observer"}:
                    assert result["status"] == "reported_snapshot"
                    assert result["live_connection"] is False and result["verified"] is False
                else:
                    assert result["read_only"] is True
            if feature_id in {"haven.neural-foundry", "haven.neuroweave-inspector"}:
                arguments = {"documents": [{"content_b64": encoded}]}
            else:
                arguments = {"artifact_b64": encoded}
                if feature_id == "haven.strata":
                    arguments["kind"] = "strata-manifest"
                elif feature_id == "haven.creator":
                    arguments["kind"] = "cartographer-project"
            invalid = invoke(feature_id, parameters=arguments)
            assert not invalid["ok"], (feature_id, invalid)
            assert "synthetic-never-record-this" not in repr(invalid)
            assert encoded not in repr(invalid)
            assert not invoke(feature_id, scope_id="unknown-scope", parameters=arguments)["ok"]
            assert not ipc(dispatcher, "features.action", action="run",
                           feature_id=feature_id, command="execute", parameters={})["ok"]
            assert invoke(feature_id, "disable")["ok"]
            assert not invoke(feature_id, parameters=arguments)["ok"]
            assert invoke(feature_id, "uninstall")["ok"]
        assert encoded not in repr(server.director.store.events)
        assert "synthetic-never-record-this" not in repr(server.director.store.events)
        assert "synthetic-never-record-this" not in (tmp_path / "features.json").read_text()
        for journal in server.faults.root.glob("*.json"):
            assert encoded not in journal.read_text()
            assert "synthetic-never-record-this" not in journal.read_text()


def test_native_picker_is_bounded_and_explicit():
    desktop = Path(__file__).resolve().parents[1] / "native" / "Haven.Desktop"
    picker = (desktop / "MainWindow.ReviewedArtifacts.cs").read_text()
    wiring = (desktop / "MainWindow.LocalWorkflows.cs").read_text()
    ids = picker.split("ReviewedArtifactIds = ", 1)[1].split("};", 1)[0]
    assert set(re.findall(r'"(haven\.[a-z-]+)"', ids)) == set(EXPECTED)
    assert "MaxReviewedArtifactBytes = 384 * 1024" in picker
    assert "MaxReviewedDocuments = 4" in picker
    assert "PickSingleFileAsync" in picker and "PickMultipleFilesAsync" in picker
    assert "LoadAsync((uint)remaining + 1)" in picker
    assert "file.Path" not in picker
    assert "if (selected.Parameters is null)" in wiring
    assert "if (!ReferenceEquals(client, _client)) return;" in wiring
