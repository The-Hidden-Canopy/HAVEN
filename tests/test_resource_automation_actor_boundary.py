"""Resource-automation approval preserves the acting local identity."""
from datetime import datetime, timezone

import pytest

from haven.core.domain import Principal, RoleTier
from haven.ipc import request_message
from haven.web.server import HavenWebServer, make_server


NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.delenv("HAVEN_DATA_DIR", raising=False)
    monkeypatch.delenv("HAVEN_MODELS_ROOT", raising=False)
    monkeypatch.setattr(HavenWebServer, "server_bind", lambda self: None)
    monkeypatch.setattr(HavenWebServer, "server_activate", lambda self: None)
    instance, _ = make_server(0, data_dir=tmp_path / "data", models_root=tmp_path / "models", clock=lambda: NOW)
    instance.resource_automations.stop()
    try:
        yield instance
    finally:
        instance.server_close()


def dispatch(server, method, **params):
    return server.build_ipc_dispatcher()(request_message("synthetic-actor", method, params))


def propose(server):
    spec = {
        "spec_id": "synthetic-spec", "household_id": server.director.household_id,
        "trigger": {"kind": "deadline", "parameters": [["source_kind", "task"]]},
        "selector": {"parameters": []},
        "action": {"domain": "computer", "action": "computer.noop", "consequence_class": "reversible_local",
                   "parameters": [["resource_id", "synthetic-resource"]]},
        "source_text": "Synthetic test", "created_by": server.identity.principal_id,
    }
    response = dispatch(server, "resource_automations.create", rule_id="synthetic-rule", spec=spec)
    assert response["ok"] and response["result"]["automation"]["status"] == "proposed"


def test_undeclared_owner_cannot_approve(server):
    assert server.director.has_declared_owner is False
    propose(server)
    response = dispatch(server, "resource_automations.approve", rule_id="synthetic-rule",
                        justification="Synthetic attempt")
    assert not response["ok"] or not response["result"]["ok"]
    assert server.resource_automations.rules()[0].status.value == "proposed"
    assert not any(event.status.value == "allow" for event in server.resource_automations.lifecycle_events())


def test_member_cannot_be_substituted_with_declared_owner(server, monkeypatch):
    declared = dispatch(server, "setup.household.people.add", name="Sample Owner", role="owner")
    assert declared["ok"] and server.director.has_declared_owner
    propose(server)
    member = Principal(actor_id="synthetic-member", household_id=server.director.household_id,
                       role_tier=RoleTier.MEMBER)
    monkeypatch.setattr(server.identity, "current_principal", lambda: member)
    response = dispatch(server, "resource_automations.approve", rule_id="synthetic-rule",
                        justification="Synthetic attempt")
    assert not response["ok"] or not response["result"]["ok"]
    assert server.resource_automations.rules()[0].status.value == "proposed"
    events = server.resource_automations.lifecycle_events()
    assert events[-1].actor_id == member.actor_id and events[-1].status.value == "deny"


def test_declared_owner_approval_is_attributed_to_acting_principal(server):
    declared = dispatch(server, "setup.household.people.add", name="Sample Owner", role="owner")
    assert declared["ok"] and server.director.has_declared_owner
    propose(server)
    actor = server.identity.current_principal()
    response = dispatch(server, "resource_automations.approve", rule_id="synthetic-rule",
                        justification="Synthetic approval")
    assert response["ok"] and response["result"]["ok"]
    assert response["result"]["audit_event"]["actor_id"] == actor.actor_id
    assert response["result"]["audit_event"]["transition"] == "approve"


def test_legacy_placeholder_approval_stays_visible_but_cannot_dispatch(server, monkeypatch):
    propose(server)
    placeholder = Principal(actor_id="no_owner_declared", household_id=server.director.household_id,
                            role_tier=RoleTier.OWNER)
    legacy = server.resource_automations.approve("synthetic-rule", principal=placeholder,
                                                justification="Synthetic historical approval", now=NOW)
    assert legacy.status.value == "allow"
    declared = dispatch(server, "setup.household.people.add", name="Sample Owner", role="owner")
    assert declared["ok"] and server.director.has_declared_owner
    server.resource_automations.stop()
    server.resource_automations.rebind_storage(server.resource_automations.path)
    task = dispatch(server, "tasks.create", title="Synthetic due task", due_at=NOW.isoformat())
    assert task["ok"]
    calls = []
    monkeypatch.setitem(server.resource_automations._scheduler._dispatch, "computer",
                        lambda **kwargs: calls.append(kwargs) or {"ok": True, "success": True})
    result = dispatch(server, "resource_automations.tick")
    assert result["ok"] and result["result"]["outcomes"] == [] and calls == []
    listed = dispatch(server, "resource_automations.list")["result"]
    assert listed["automations"][0]["status"] == "approved"
    assert listed["scheduler"][0]["review_required"] is True
    assert any(event.actor_id == "no_owner_declared" for event in server.resource_automations.lifecycle_events())
    revoked = dispatch(server, "resource_automations.revoke", rule_id="synthetic-rule",
                       justification="Review the historical approval")
    assert revoked["ok"] and revoked["result"]["ok"]
    replacement = dispatch(server, "resource_automations.create", rule_id="reviewed-rule",
                           spec=listed["automations"][0]["spec"])
    assert replacement["ok"] and replacement["result"]["ok"]
    approved = dispatch(server, "resource_automations.approve", rule_id="reviewed-rule",
                        justification="Synthetic owner review")
    assert approved["ok"] and approved["result"]["ok"]
    assert approved["result"]["audit_event"]["actor_id"] == server.identity.current_principal().actor_id
    executed = dispatch(server, "resource_automations.tick")
    assert executed["ok"] and [row["rule_id"] for row in executed["result"]["outcomes"]] == ["reviewed-rule"]
    assert len(calls) == 1
