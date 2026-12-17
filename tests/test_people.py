"""Offline People: vCards, approved notes, disambiguation, and task proposals."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import socket
import threading
from http.client import HTTPConnection

from haven.application import TaskService
from haven.domains.projects import ProjectStore
from haven.domains.tasks import TaskStore
from haven.ontology import OntologyStore
from haven.people import PeopleService, PeopleStore, next_weekday, parse_vcards
from haven.resources import ResourceStore
from haven.web.installation_files import installation_file_names
from haven.web.server import make_server
from haven.ipc import request_message

NOW = datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc)
SESSION = "people-test-session"

TWO_RAYS = """BEGIN:VCARD\r
VERSION:4.0\r
UID:urn:uuid:ray-chen\r
FN:Ray Chen\r
N:Chen;Ray;;;\r
EMAIL:ray.chen@example.test\r
NOTE:This unapproved vCard note must not become a HAVEN note.\r
END:VCARD\r
BEGIN:VCARD\r
VERSION:4.0\r
UID:urn:uuid:ray-diaz\r
FN:Ray Diaz\r
N:Diaz;Ray;;;\r
TEL;VALUE=uri:tel:+1-555-0100\r
END:VCARD\r
"""


def _service(root, *, household_members=()):
    tasks = TaskService(
        store=TaskStore(root / "tasks.db"),
        projects=ProjectStore(root / "projects.db"),
        resources=ResourceStore(root / "resources.db"),
        ontology=OntologyStore(root / "ontology.db"),
        clock=lambda: NOW,
    )
    return PeopleService(
        PeopleStore(root / "contacts.db"),
        tasks=tasks,
        scope_id="scope:personal",
        visible_scopes=("scope:personal",),
        principal_id="principal:owner",
        household_members=household_members,
        clock=lambda: NOW,
    )


def test_vcard_round_trip_unfolding_escaping_and_repeat_import(tmp_path):
    source = (
        "BEGIN:VCARD\r\nVERSION:4.0\r\nUID:ray-folded\r\n"
        "FN:Ray\\,\r\n  Chen\r\nN:Chen;Ray;;;\r\nNICKNAME:R\\;C\r\n"
        "ORG:Hidden Canopy;Very long organization unit name that is folded onto the next line\r\n"
        "TITLE:Neighbor\r\nURL:https://example.test/ray\r\nBDAY:1980-02-03\r\nEND:VCARD\r\n"
    )
    service = _service(tmp_path)
    imported = service.import_vcards(source)
    assert imported["ok"], imported
    person = imported["people"][0]
    assert person["display_name"] == "Ray, Chen"
    assert person["nicknames"] == ["R;C"]
    assert person["organization"] == "Hidden Canopy"
    assert person["household_person_id"] is None
    assert service.get(person["person_id"])["person"]["notes"] == []

    exported = service.export_vcards()["vcard"]
    assert "FN:Ray\\, Chen" in exported
    assert "NOTE:" not in exported
    assert all(len(line.encode("utf-8")) <= 75 for line in exported.split("\r\n"))
    assert parse_vcards(exported)[0].display_name == "Ray, Chen"

    again = service.import_vcards(exported)
    assert again["ok"] and len(service.list()["people"]) == 1
    assert again["people"][0]["person_id"] == person["person_id"]


def test_note_approval_and_household_link_are_explicit(tmp_path):
    service = _service(tmp_path, household_members=({"person_id": "resident-ray", "role": "member"},))
    person = service.create(display_name="Ray Example")["person"]
    refused = service.save_note(person_id=person["person_id"], body="Call Ray", approved=False)
    assert refused["error"] == "note_approval_required"
    assert service.get(person["person_id"])["person"]["notes"] == []

    saved = service.save_note(person_id=person["person_id"], body="Call Ray", approved=True)
    assert saved["note"]["approved_by"] == "principal:owner"
    unknown = service.link_household_member(
        person_id=person["person_id"], household_person_id="not-declared"
    )
    assert unknown["error"] == "household_member_not_found"
    linked = service.link_household_member(
        person_id=person["person_id"], household_person_id="resident-ray"
    )
    assert linked["person"]["household_person_id"] == "resident-ray"
    assert "role" not in linked["person"]


def test_ray_follow_up_survives_restart_with_ambiguity_and_zero_network(tmp_path, monkeypatch):
    attempts = []

    def blocked(*args, **kwargs):
        attempts.append((args, kwargs))
        raise AssertionError("People attempted network access")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket.socket, "sendto", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)

    service = _service(tmp_path)
    imported = service.import_vcards(TWO_RAYS)
    ray = imported["people"][0]
    due = next_weekday("Friday", now=NOW)
    saved = service.save_follow_up(
        person_id=ray["person_id"],
        body="Follow up with Ray Friday",
        title="Follow up with Ray Friday",
        due_at=due,
        approved=True,
    )
    assert saved["ok"], saved
    assert saved["task"]["state"] == "proposed"
    assert saved["task"]["due_at"] == due.isoformat()
    assert saved["note"]["note_id"] in saved["task"]["source_refs"]
    service.close()

    restarted = _service(tmp_path)
    answer = restarted.ask("Ray")
    assert answer["status"] == "ambiguous"
    assert answer["question"] == "Which Ray do you mean: Ray Chen or Ray Diaz?"
    chen = next(person for person in answer["matches"] if person["display_name"] == "Ray Chen")
    assert [note["body"] for note in chen["notes"]] == ["Follow up with Ray Friday"]
    assert chen["followups"][0]["state"] == "proposed"
    assert "Follow up with Ray Friday" in answer["answer"]
    assert restarted.answer_query("Which Ray and why?") == answer["answer"]
    assert not attempts


@contextmanager
def _boot(root):
    server, _ = make_server(
        0, data_dir=root, clock=lambda: NOW, session_token=SESSION
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _ipc(server, method, **params):
    response = server.build_ipc_dispatcher()(request_message(f"test:{method}", method, params))
    assert response["ok"], response
    return response["result"]


def _http(server, method, path, payload=None):
    connection = HTTPConnection("127.0.0.1", server.server_address[1], timeout=15)
    headers = {"Content-Type": "application/json", "Cookie": f"haven_session={SESSION}"}
    connection.request(method, path, json.dumps(payload) if payload is not None else None, headers)
    response = connection.getresponse()
    status, body = response.status, json.loads(response.read())
    connection.close()
    return status, body


def test_people_real_ipc_http_chat_and_restart(tmp_path, monkeypatch):
    with _boot(tmp_path) as server:
        imported = _ipc(server, "people.contacts.import_vcards", vcard=TWO_RAYS)
        assert imported["imported"] == 2
        ray_id = imported["people"][0]["person_id"]
        household = _ipc(
            server, "setup.household.people.add", name="Resident Ray", role="member"
        )
        assert household["ok"]
        assert all(person["name"] != "Ray Chen" for person in _ipc(server, "people.list")["people"])
        linked = _ipc(
            server, "people.contacts.household.link",
            person_id=ray_id, household_person_id="resident_ray",
        )
        assert linked["person"]["household_person_id"] == "resident_ray"
        assert "role" not in linked["person"]

        status, refused = _http(server, "POST", "/api/contacts/notes", {
            "person_id": ray_id, "body": "Unapproved", "approved": False,
        })
        assert status == 400 and refused["error"] == "note_approval_required"
        status, note = _http(server, "POST", "/api/contacts/notes", {
            "person_id": ray_id, "body": "Follow up with Ray Friday", "approved": True,
        })
        assert status == 200 and note["ok"]
        assert note["note"]["approved_by"] == server.identity.principal_id
        status, followup = _http(server, "POST", "/api/contacts/follow-ups", {
            "person_id": ray_id, "note_id": note["note"]["note_id"],
            "title": "Follow up with Ray Friday", "weekday": "Friday",
            "scope_id": "forged", "created_by": "forged", "state": "open",
        })
        assert status == 200 and followup["task"]["state"] == "proposed", followup
        assert followup["task"]["scope_id"] == server.identity.personal_scope_id
        assert followup["task"]["created_by"] == server.identity.principal_id
        status, exported = _http(server, "GET", "/api/contacts/export")
        assert status == 200 and exported["exported"] == 2
        status, reimported = _http(server, "POST", "/api/contacts/import", {"vcard": exported["vcard"]})
        assert status == 200 and reimported["imported"] == 2
        assert len(_ipc(server, "people.contacts.list")["people"]) == 2
        status, found = _http(server, "GET", "/api/contacts/search?name=Ray")
        assert status == 200 and found["status"] == "ambiguous"

        def unexpected_provider_call(*args, **kwargs):
            raise AssertionError("People query reached the intelligence provider")

        monkeypatch.setattr(
            server.director.runtime.intelligence_provider, "interpret_intent", unexpected_provider_call
        )
        chat = _ipc(server, "composer.ask", text="Which Ray and why?")
        response = chat["conversation"][-1]["text"]
        assert "Which Ray do you mean" in response
        assert "Follow up with Ray Friday" in response
        accepted = _ipc(
            server, "tasks.update", task_id=followup["task"]["task_id"],
            revision=followup["task"]["revision"], state="open",
        )
        assert accepted["task"]["state"] == "open"

    with _boot(tmp_path) as server:
        status, answer = _http(server, "GET", "/api/contacts/ask?name=Ray")
        assert status == 200 and answer["status"] == "ambiguous"
        chen = next(person for person in answer["matches"] if person["display_name"] == "Ray Chen")
        assert chen["notes"][0]["body"] == "Follow up with Ray Friday"
        assert chen["followups"][0]["title"] == "Follow up with Ray Friday"
        assert "contacts.db" in installation_file_names(tmp_path)
