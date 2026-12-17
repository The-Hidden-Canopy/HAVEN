"""Adversarial read-scope tests using disposable local stores and no listener."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from haven.ipc import request_message
from haven.knowledge import Claim, ClaimProvenance, ClaimState
from haven.resources import ResourceRecord
from haven.search import SearchQuery
from haven.web.server import HavenWebServer, _Handler, make_server


NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.delenv("HAVEN_DATA_DIR", raising=False)
    monkeypatch.delenv("HAVEN_MODELS_ROOT", raising=False)
    monkeypatch.setattr(HavenWebServer, "server_bind", lambda self: None)
    monkeypatch.setattr(HavenWebServer, "server_activate", lambda self: None)
    instance, _ = make_server(0, data_dir=tmp_path / "data", models_root=tmp_path / "models", clock=lambda: NOW)
    instance.resource_automations.stop()
    for identifier, scope in (("doc:personal", instance.identity.personal_scope_id),
                              ("doc:household", instance.director.household_id),
                              ("doc:foreign", "scope:foreign")):
        instance.resources.save(ResourceRecord(resource_id=identifier, resource_type="document", scope_id=scope,
                                provider_id="synthetic", title="Synthetic shared notes", locator=None,
                                capabilities=(), observed_at=NOW))
    try:
        yield instance
    finally:
        instance.server_close()


def call(server, method, **params):
    return server.build_ipc_dispatcher()(request_message("scope-test", method, params))


def test_empty_authorized_search_differs_from_internal_unrestricted_query(server):
    assert server.search.search(SearchQuery(text="Synthetic shared", scope_ids=())) == ()
    assert {hit.resource_id for hit in server.search.search(SearchQuery(text="Synthetic shared"))} == {
        "doc:personal", "doc:household", "doc:foreign"}


def test_ipc_search_narrows_or_denies_explicit_scopes(server):
    personal = server.identity.personal_scope_id
    normal = call(server, "search.query", text="Synthetic shared")
    assert {hit["resource_id"] for hit in normal["result"]["hits"]} == {"doc:personal", "doc:household"}
    narrowed = call(server, "search.query", text="Synthetic shared", scope_ids=[personal])
    assert [hit["resource_id"] for hit in narrowed["result"]["hits"]] == ["doc:personal"]
    empty = call(server, "search.query", text="Synthetic shared", scope_ids=[])
    assert empty["ok"] and empty["result"]["hits"] == []
    assert not call(server, "search.query", text="Synthetic shared", scope_ids=["scope:foreign"])["ok"]


def test_narrowed_claim_search_preserves_disputed_state_and_empty_scope(server):
    personal = server.identity.personal_scope_id
    household = server.director.household_id
    for name, scope, source in (("personal", personal, "doc:personal"),
                                ("household", household, "doc:household")):
        server.claims.save(Claim(claim_id=f"claim:{name}", scope_id=scope,
                                proposition="Synthetic contested proposition", state=ClaimState.DISPUTED,
                                source_refs=(source,), evidence_refs=(), created_at=NOW,
                                provenance=ClaimProvenance.USER_REPORTED))
    claims = call(server, "knowledge.claims", scope_ids=[personal])
    assert [item["claim_id"] for item in claims["result"]["claims"]] == ["claim:personal"]
    assert claims["result"]["claims"][0]["state"] == "disputed"
    assert call(server, "knowledge.claims", scope_ids=[])["result"]["claims"] == []
    hits = call(server, "search.query", text="contested proposition", scope_ids=[personal])["result"]["hits"]
    assert [item["resource_id"] for item in hits] == ["doc:personal"]
    assert "disputed" in hits[0]["reason"]


def test_ipc_search_rechecks_scope_before_return(server, monkeypatch):
    original = server.search.search

    def revoke_after_search(query):
        hits = original(query)
        for member in server.scope_store.memberships_for(server.identity.principal_id, now=NOW):
            server.scope_store.add_membership(replace(member, valid_until=NOW))
        return hits

    monkeypatch.setattr(server.search, "search", revoke_after_search)
    result = call(server, "search.query", text="Synthetic shared")
    assert not result["ok"] or result["result"]["hits"] == []


def test_http_search_honors_scope_subset_without_network_listener(server):
    class HandlerProbe:
        _visible_scope_ids = _Handler._visible_scope_ids
        _send_search = _Handler._send_search
        _claim_payload = _Handler._claim_payload

        def __init__(self, instance):
            self.server = instance
            self.search = instance.search
            self.response = None

        def _send_json(self, status, payload):
            self.response = (status, payload)

    handler = HandlerProbe(server)
    handler._send_search({"q": ["Synthetic shared"], "scope": [server.identity.personal_scope_id]})
    status, payload = handler.response
    assert status == 200 and [hit["resource_id"] for hit in payload["hits"]] == ["doc:personal"]
    handler._send_search({"q": ["Synthetic shared"], "scope": ["scope:foreign"]})
    assert handler.response[0] == 403


def test_archived_scope_and_expired_memberships_cannot_expose_search(server):
    personal = server.identity.personal_scope_id
    server.scope_store.save_scope(replace(server.scope_store.get_scope(personal), status="archived"))
    assert personal not in server.identity.visible_scope_ids()
    result = call(server, "search.query", text="Synthetic shared")
    assert [hit["resource_id"] for hit in result["result"]["hits"]] == ["doc:household"]
    for member in server.scope_store.memberships_for(server.identity.principal_id, now=NOW):
        server.scope_store.add_membership(replace(member, valid_until=NOW))
    assert server.identity.visible_scope_ids() == ()
    result = call(server, "search.query", text="Synthetic shared")
    assert result["ok"] and result["result"]["hits"] == []


@pytest.mark.parametrize("membership_state,as_of", [
    ("expired", NOW - timedelta(days=1)), ("not_yet_valid", NOW + timedelta(days=1)),
])
def test_context_as_of_cannot_change_current_authorization(server, membership_state, as_of):
    personal = server.identity.personal_scope_id
    members = server.scope_store.memberships_for(server.identity.principal_id, now=NOW)
    for member in members:
        replacement = replace(member, valid_from=NOW - timedelta(days=2), valid_until=NOW) if membership_state == "expired" else replace(
            member, valid_from=NOW + timedelta(hours=1))
        server.scope_store.add_membership(replacement)
    assert personal not in server.identity.visible_scope_ids()
    result = call(server, "context.preview", query="Synthetic shared", domain_hints=["resources"],
                  as_of=as_of.isoformat())
    assert result["ok"] and result["result"]["bundle"]["slices"] == []


def test_context_rechecks_scope_before_return(server, monkeypatch):
    original = server.context._resource_candidates

    def revoke_after_read(*args, **kwargs):
        candidates = original(*args, **kwargs)
        for member in server.scope_store.memberships_for(server.identity.principal_id, now=NOW):
            server.scope_store.add_membership(replace(member, valid_until=NOW))
        return candidates

    monkeypatch.setattr(server.context, "_resource_candidates", revoke_after_read)
    result = call(server, "context.preview", query="Synthetic shared", domain_hints=["resources"])
    assert not result["ok"] or result["result"]["bundle"]["slices"] == []


def test_context_rechecks_principal_before_return(server, monkeypatch):
    original = server.context._resource_candidates
    initial_principal = server.identity.current_principal()

    def change_principal_after_read(*args, **kwargs):
        candidates = original(*args, **kwargs)
        monkeypatch.setattr(server.identity, "current_principal",
                            lambda: replace(initial_principal, actor_id="principal:other"))
        return candidates

    monkeypatch.setattr(server.context, "_resource_candidates", change_principal_after_read)
    result = call(server, "context.preview", query="Synthetic shared", domain_hints=["resources"])
    assert not result["ok"] or result["result"]["bundle"]["slices"] == []


def test_context_current_authorized_scope_still_returns_evidence(server):
    result = call(server, "context.preview", query="Synthetic shared", domain_hints=["resources"])
    assert result["ok"]
    refs = {item["ref"] for item in result["result"]["bundle"]["slices"]}
    assert {"doc:personal", "doc:household"} <= refs and "doc:foreign" not in refs


def test_context_ipc_exposes_task_state_and_actual_assembly_time(server):
    created = call(server, "tasks.create", title="Synthetic proposal", detail="Needs review", state="proposed")
    assert created["ok"] and created["result"]["task"]["state"] == "proposed"
    requested = NOW - timedelta(hours=1)
    response = call(server, "context.preview", query="Synthetic proposal", domain_hints=["tasks"],
                    as_of=requested.isoformat())
    assert response["ok"]
    bundle = response["result"]["bundle"]
    assert bundle["created_at"] == NOW.isoformat() and bundle["as_of"] == requested.isoformat()
    assert bundle["historical_snapshot_available"] is False
    item = bundle["slices"][0]
    assert item["task_state"] == "proposed" and item["freshness"] == "unknown"
    assert item["recorded_at"] == NOW.isoformat() and item["observed_at"] is None


def test_ipc_can_clear_due_and_assignment_without_clearing_omitted_fields(server):
    created = call(server, "tasks.create", title="Synthetic task", assignee_person_id="person:synthetic",
                   due_at=(NOW + timedelta(days=1)).isoformat())["result"]["task"]
    omitted = call(server, "tasks.update", task_id=created["task_id"], revision=created["revision"], title="Renamed")
    assert omitted["ok"] and omitted["result"]["task"]["assignee_person_id"] == "person:synthetic"
    assert omitted["result"]["task"]["due_at"] is not None
    updated = omitted["result"]["task"]
    invalid = call(server, "tasks.update", task_id=created["task_id"], revision=updated["revision"],
                   assignee_person_id=7)
    assert not invalid["ok"] and server.tasks_store.get(created["task_id"]).revision == updated["revision"]
    naive = call(server, "tasks.update", task_id=created["task_id"], revision=updated["revision"],
                 due_at="2026-12-04T12:00:00")
    assert not naive["ok"] and server.tasks_store.get(created["task_id"]).revision == updated["revision"]
    cleared = call(server, "tasks.update", task_id=created["task_id"], revision=updated["revision"],
                   assignee_person_id=None, due_at=None)
    assert cleared["ok"] and cleared["result"]["task"]["assignee_person_id"] is None
    assert cleared["result"]["task"]["due_at"] is None


def test_recurring_task_emits_distinct_completion_and_creation_feed_events(server):
    created = call(server, "tasks.create", title="Synthetic recurring task",
                   due_at=(NOW + timedelta(days=1)).isoformat(), recurrence="weekly")["result"]["task"]
    completed = call(server, "tasks.complete", task_id=created["task_id"], revision=created["revision"])
    assert completed["ok"] and completed["result"]["ok"]
    next_task = completed["result"]["next_occurrence"]
    events = server.automation_events.recent()
    relevant = [(event.event_name, event.as_dict().get("task_id")) for event in events
                if event.as_dict().get("task_id") in {created["task_id"], next_task["task_id"]}]
    assert relevant == [("task.created", created["task_id"]),
                        ("task.status_changed", created["task_id"]),
                        ("task.created", next_task["task_id"])]
