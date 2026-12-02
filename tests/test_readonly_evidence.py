"""User-facing read-only composer mode over the current Core IPC adapter."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from haven.ipc import request_message
from haven.knowledge.claims import Claim, ClaimProvenance, ClaimState
from haven.resources import ResourceRecord
from haven.web.server import make_server

NOW = datetime(2026, 10, 14, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def server(tmp_path):
    instance, _ = make_server(0, data_dir=tmp_path / "data", clock=lambda: NOW)
    try:
        yield instance
    finally:
        instance.server_close()


def call(server, method, params):
    return server.build_ipc_dispatcher()(request_message("test-" + method, method, params))


def result(server, method, params):
    response = call(server, method, params)
    assert response["ok"], response
    return response["result"]


def test_native_composer_evidence_uses_scope_and_never_calls_chat_or_model(server, monkeypatch):
    visible = server.identity.personal_scope_id
    for resource_id, scope, stale in (
        ("record:visible", visible, False),
        ("record:stale", visible, True),
        ("record:private", "scope:unavailable", False),
    ):
        server.resources.save(ResourceRecord(
            resource_id=resource_id, resource_type="document", scope_id=scope,
            provider_id="fixture", title="Proposal notes", observed_at=NOW,
            locator=None, capabilities=("read",), stale=stale,
        ))
    project = result(server, "projects.create", {"title": "Proposal delivery"})
    task = result(server, "tasks.create", {"title": "Proposal review"})
    monkeypatch.setattr(server.director, "chat", lambda *a, **k: pytest.fail("Evidence must not call chat"))
    before_projects = result(server, "projects.list", {})
    before_tasks = result(server, "tasks.list", {})
    before = server.director.state()
    evidence = result(server, "context.answer", {"query": "proposal"})
    assert evidence["mode"] == "local_evidence"
    assert "no action was taken" in evidence["summary"]
    slices = evidence["bundle"]["slices"]
    assert {s["domain"] for s in slices} >= {"projects", "tasks", "resources"}
    assert "record:visible" in {s["ref"] for s in slices}
    encoded = json.dumps(evidence)
    assert "record:private" not in encoded and "record:stale" not in encoded
    assert all(s["scope_id"] == visible for s in slices)
    assert any(s["source_refs"] for s in slices)
    assert result(server, "projects.list", {}) == before_projects
    assert result(server, "tasks.list", {}) == before_tasks
    after = server.director.state()
    assert after["conversation"] == before["conversation"]
    assert after["pending"] == before["pending"]


@pytest.mark.parametrize("params", [
    {"query": "proposal", "scope_ids": ["scope:private"]},
    {"query": "proposal", "principal_id": "principal:other"},
    {"query": " "},
    {"query": "x" * 2001},
    {"query": "proposal", "include_stale": True},
])
def test_local_answer_rejects_scope_and_budget_overrides(server, params):
    response = call(server, "context.answer", params)
    assert response["ok"] is False
    assert "bundle" not in response
    if "scope_ids" in params:
        assert "scope:private" not in json.dumps(response)


def test_local_answer_reports_no_match_without_claiming_absence(server, monkeypatch):
    monkeypatch.setattr(server.director, "chat", lambda *args: pytest.fail("Not a chat request"))
    answer = result(server, "context.answer", {"query": "synthetic-unmatched-sentinel"})
    assert answer["bundle"]["slices"] == []
    assert "does not prove none exist" in answer["summary"]
    assert "no action was taken" in answer["summary"]


def test_local_answer_keeps_disputed_belief_explicit(server):
    scope = server.identity.personal_scope_id
    server.claims.save(Claim(
        claim_id="claim:synthetic", scope_id=scope,
        proposition="Synthetic proposal deadline is Friday",
        state=ClaimState.DISPUTED, source_refs=(), evidence_refs=(),
        created_at=NOW, confidence=0.4,
        provenance=ClaimProvenance.DOCUMENT_STATED,
    ))
    answer = result(server, "context.answer", {"query": "deadline"})
    slice_ = next(s for s in answer["bundle"]["slices"] if s["domain"] == "claims")
    assert slice_["claim_state"] == "disputed"
    assert slice_["evidence_kind"] == "admitted_claim"
    assert slice_["confidence"] == 0.4
    assert slice_["source_refs"] == []


def test_native_control_selects_readonly_route_without_replacing_regular_ask():
    native = Path(__file__).resolve().parents[1] / "native/Haven.Desktop"
    xaml = (native / "MainWindow.xaml").read_text(encoding="utf8")
    client = (native / "Services/HavenCoreClient.cs").read_text(encoding="utf8")
    code = (native / "MainWindow.Composer.cs").read_text(encoding="utf8")
    assert 'x:Name="ComposerLocalEvidence"' in xaml
    assert 'RequestResultAsync("context.answer"' in client
    assert 'RequestResultAsync("composer.ask"' in client
    assert "if (localEvidence)" in code and "FindLocalEvidenceAsync(text)" in code
    assert "RenderContextEvidence" in code and "AskAsync(text)" in code
    assert 'GetString(record, "claim_state")' in code
    assert 'Enumerate(record, "source_refs")' in code

def test_native_main_window_is_well_formed_xml():
    # XAML compilation is a separate gate. This catches duplicate namespace
    # declarations even on hosts without WinUI developer tooling.
    import os
    import xml.etree.ElementTree as ET
    native = Path(__file__).resolve().parents[1] / "native/Haven.Desktop"
    views = []
    for directory, children, files in os.walk(native):
        children[:] = [name for name in children if name not in {"bin", "obj"} and not name.startswith("bin-")]
        views.extend(Path(directory) / name for name in files if name.lower().endswith(".xaml"))
    assert views
    for view in views:
        ET.fromstring(view.read_bytes())
