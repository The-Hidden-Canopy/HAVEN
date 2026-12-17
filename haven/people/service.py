"""Offline People workflows: contacts, approved notes, and follow-up proposals."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import re
from typing import Callable
from uuid import uuid4

from .models import ApprovedNote, PersonRecord
from .store import PeopleStore, note_to_dict, person_to_dict
from .vcard import VCardError, parse_vcards, people_to_vcards

_DEFAULT_CLOCK = lambda: datetime.now(timezone.utc)  # noqa: E731
_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}


def _fail(code: str, message: str, **extra) -> dict:
    return {"ok": False, "error": code, "message": message, **extra}


def _value(value):
    return value() if callable(value) else value


def _string_tuple(value, *, name: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"{name} must be a list of strings")
    return tuple(value)


def next_weekday(weekday: str, *, now: datetime) -> datetime:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    try:
        target = _WEEKDAYS[weekday.strip().casefold()]
    except (AttributeError, KeyError) as exc:
        raise ValueError("weekday must be a day name from Monday through Sunday") from exc
    days = (target - now.weekday()) % 7 or 7
    return (now + timedelta(days=days)).replace(hour=9, minute=0, second=0, microsecond=0)


class PeopleService:
    def __init__(
        self,
        store: PeopleStore,
        *,
        tasks=None,
        scope_id: str | Callable[[], str] | None = None,
        visible_scopes: tuple[str, ...] | Callable[[], tuple[str, ...]] = (),
        principal_id: str | Callable[[], str] = "local",
        household_members=(),
        clock=_DEFAULT_CLOCK,
    ) -> None:
        self.store = store
        self._tasks = tasks
        self._scope_id = scope_id
        self._visible_scopes = visible_scopes
        self._principal_id = principal_id
        self._household_members = household_members
        self._clock = clock

    def _person(self, person_id) -> PersonRecord | None:
        if not isinstance(person_id, str) or not person_id.strip():
            return None
        return self.store.get(person_id.strip())

    def _followups(self) -> tuple[dict, ...]:
        if self._tasks is None:
            return ()
        result = self._tasks.list(tuple(_value(self._visible_scopes)), view="all")
        return tuple(result.get("tasks", ())) if result.get("ok") else ()

    def _payload(self, record: PersonRecord, followups: tuple[dict, ...]) -> dict:
        payload = person_to_dict(record)
        payload["notes"] = [note_to_dict(note) for note in self.store.notes_for(record.person_id)]
        payload["followups"] = [
            task for task in followups if record.person_id in task.get("source_refs", ())
        ]
        return payload

    def list(self) -> dict:
        followups = self._followups()
        return {"ok": True, "people": [self._payload(record, followups) for record in self.store.list()]}

    def get(self, person_id) -> dict:
        record = self._person(person_id)
        if record is None:
            return _fail("person_not_found", "Person not found.")
        return {"ok": True, "person": self._payload(record, self._followups())}

    def create(self, *, display_name, **fields) -> dict:
        now = self._clock()
        try:
            record = PersonRecord(
                person_id=f"person:{uuid4()}",
                display_name=display_name,
                created_at=now,
                updated_at=now,
                given_name=fields.get("given_name"),
                family_name=fields.get("family_name"),
                nicknames=_string_tuple(fields.get("nicknames", ()), name="nicknames"),
                emails=_string_tuple(fields.get("emails", ()), name="emails"),
                phones=_string_tuple(fields.get("phones", ()), name="phones"),
                organization=fields.get("organization"),
                title=fields.get("title"),
                urls=_string_tuple(fields.get("urls", ()), name="urls"),
                birthday=fields.get("birthday"),
            )
        except (TypeError, ValueError) as exc:
            return _fail("request_invalid", str(exc))
        self.store.save(record)
        return {"ok": True, "person": person_to_dict(record)}

    def find(self, name) -> dict:
        if not isinstance(name, str) or not name.strip():
            return _fail("request_invalid", "A non-empty name is required.")
        followups = self._followups()
        matches = tuple(self._payload(record, followups) for record in self.store.find_by_name(name.strip()))
        status = "no_match" if not matches else "match" if len(matches) == 1 else "ambiguous"
        return {"ok": True, "status": status, "query": name.strip(), "matches": matches}

    def ask(self, name) -> dict:
        result = self.find(name)
        if not result.get("ok"):
            return result
        matches = result["matches"]
        if not matches:
            result["answer"] = f"I don't have anyone named {result['query']} in People."
            return result
        reasons = [f"{person['display_name']}: {self._reason(person)}" for person in matches]
        if len(matches) > 1:
            names = " or ".join(person["display_name"] for person in matches)
            result["question"] = f"Which {result['query']} do you mean: {names}?"
            result["answer"] = result["question"] + " " + " ".join(reasons)
        else:
            result["person"] = matches[0]
            result["answer"] = reasons[0]
        return result

    def _reason(self, person: dict) -> str:
        notes = person.get("notes", ())
        followups = person.get("followups", ())
        parts = [note["body"] for note in notes]
        for task in followups:
            label = "Follow-up proposed" if task.get("state") == "proposed" else "Follow-up"
            if task.get("due_at"):
                parts.append(f"{label} for {task['due_at']}: {task['title']}.")
            else:
                parts.append(f"{label}: {task['title']}.")
        return " ".join(parts) if parts else "No approved notes or follow-up proposals."

    def answer_query(self, text) -> str | None:
        if not isinstance(text, str):
            return None
        normalized = " ".join(text.strip().split()).rstrip(".!?")
        if normalized.casefold() in ("who is home", "who's home", "who is at home", "who's at home"):
            return None
        patterns = (
            r"^which\s+(.+?)\s+and\s+why$",
            r"^(?:who is|who's|find|tell me about)\s+(.+?)(?:\s+and\s+why)?$",
            r"^what do (?:you|we) know about\s+(.+?)(?:\s+and\s+why)?$",
        )
        for pattern in patterns:
            match = re.match(pattern, normalized, flags=re.IGNORECASE)
            if match:
                return self.ask(match.group(1))["answer"]
        return None

    def save_note(self, *, person_id, body, approved=False) -> dict:
        if approved is not True:
            return _fail("note_approval_required", "Approve the note before saving it.")
        person = self._person(person_id)
        if person is None:
            return _fail("person_not_found", "Person not found.")
        now = self._clock()
        try:
            note = ApprovedNote(
                note_id=f"person-note:{uuid4()}",
                person_id=person.person_id,
                body=body,
                created_at=now,
                approved_at=now,
                approved_by=_value(self._principal_id),
            )
        except ValueError as exc:
            return _fail("request_invalid", str(exc))
        self.store.save_note(note)
        return {"ok": True, "note": note_to_dict(note)}

    def link_household_member(self, *, person_id, household_person_id=None) -> dict:
        person = self._person(person_id)
        if person is None:
            return _fail("person_not_found", "Person not found.")
        if household_person_id is not None:
            if not isinstance(household_person_id, str) or not household_person_id.strip():
                return _fail("request_invalid", "household_person_id must be a non-empty string or null.")
            household_person_id = household_person_id.strip()
            member_ids = {
                member.get("person_id") if isinstance(member, dict) else member.person_id
                for member in _value(self._household_members)
            }
            if household_person_id not in member_ids:
                return _fail("household_member_not_found", "Declared household member not found.")
        updated = replace(
            person,
            household_person_id=household_person_id,
            updated_at=self._clock(),
            revision=person.revision + 1,
        )
        self.store.save(updated)
        return {"ok": True, "person": person_to_dict(updated)}

    def import_vcards(self, text) -> dict:
        try:
            imported = parse_vcards(text, now=self._clock())
        except (VCardError, ValueError) as exc:
            return _fail("invalid_vcard", str(exc))
        now = self._clock()
        records: list[PersonRecord] = []
        by_uid = {record.vcard_uid: record for record in self.store.list() if record.vcard_uid}
        for record in imported:
            existing = by_uid.get(record.vcard_uid) if record.vcard_uid else None
            if existing is not None:
                record = replace(
                    record,
                    person_id=existing.person_id,
                    household_person_id=existing.household_person_id,
                    created_at=existing.created_at,
                    updated_at=now,
                    revision=existing.revision + 1,
                )
            records.append(record)
            if record.vcard_uid:
                by_uid[record.vcard_uid] = record
        self.store.save_many(tuple(records))
        return {
            "ok": True,
            "imported": len(records),
            "people": [person_to_dict(record) for record in records],
        }

    def export_vcards(self, person_ids=None) -> dict:
        if person_ids is None:
            records = self.store.list()
        else:
            if not isinstance(person_ids, (list, tuple)):
                return _fail("request_invalid", "person_ids must be a list.")
            selected = [self._person(person_id) for person_id in person_ids]
            if any(record is None for record in selected):
                return _fail("person_not_found", "Person not found.")
            records = tuple(selected)
        return {"ok": True, "vcard": people_to_vcards(tuple(records)), "exported": len(records)}

    def suggest_follow_up(self, *, person_id, title=None, due_at, note_id=None, detail="") -> dict:
        person = self._person(person_id)
        if person is None:
            return _fail("person_not_found", "Person not found.")
        if self._tasks is None or _value(self._scope_id) is None:
            return _fail("reminders_unavailable", "The local reminder service is unavailable.")
        if not isinstance(due_at, datetime) or due_at.tzinfo is None or due_at.utcoffset() is None:
            return _fail("request_invalid", "due_at must be a timezone-aware datetime.")
        source_refs = [person.person_id]
        if note_id is not None:
            note = self.store.get_note(note_id) if isinstance(note_id, str) else None
            if note is None or note.person_id != person.person_id:
                return _fail("note_not_found", "Approved note not found for this person.")
            source_refs.append(note.note_id)
        result = self._tasks.create(
            tuple(_value(self._visible_scopes)),
            scope_id=_value(self._scope_id),
            title=title if title is not None else f"Follow up with {person.display_name}",
            detail=detail,
            created_by=_value(self._principal_id),
            due_at=due_at,
            source_refs=tuple(source_refs),
            state="proposed",
        )
        if not result.get("ok"):
            return result
        return {"ok": True, "status": "proposed", "task": result["task"]}

    def save_follow_up(self, *, person_id, body, due_at, approved=False, title=None) -> dict:
        note = self.save_note(person_id=person_id, body=body, approved=approved)
        if not note.get("ok"):
            return note
        result = self.suggest_follow_up(
            person_id=person_id,
            title=title,
            due_at=due_at,
            note_id=note["note"]["note_id"],
            detail=note["note"]["body"],
        )
        if not result.get("ok"):
            return {**result, "note": note["note"]}
        return {**result, "note": note["note"]}

    def close(self) -> None:
        self.store.close()


__all__ = ["PeopleService", "next_weekday"]
