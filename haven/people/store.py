"""SQLite persistence for contacts and explicitly approved notes."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import ApprovedNote, PersonRecord

_SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    person_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    vcard_uid TEXT UNIQUE,
    household_person_id TEXT,
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS contacts_name ON contacts(display_name);
CREATE INDEX IF NOT EXISTS contacts_household ON contacts(household_person_id);

CREATE TABLE IF NOT EXISTS contact_notes (
    note_id TEXT PRIMARY KEY,
    person_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    data TEXT NOT NULL,
    FOREIGN KEY(person_id) REFERENCES contacts(person_id)
);
CREATE INDEX IF NOT EXISTS contact_notes_person ON contact_notes(person_id, created_at);
"""


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _parse_dt(value: object, *, name: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be an ISO datetime string")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an ISO datetime string") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return parsed


def person_to_dict(record: PersonRecord) -> dict[str, Any]:
    return {
        "person_id": record.person_id,
        "display_name": record.display_name,
        "created_at": _dt(record.created_at),
        "updated_at": _dt(record.updated_at),
        "revision": record.revision,
        "given_name": record.given_name,
        "family_name": record.family_name,
        "nicknames": list(record.nicknames),
        "emails": list(record.emails),
        "phones": list(record.phones),
        "organization": record.organization,
        "title": record.title,
        "urls": list(record.urls),
        "birthday": record.birthday,
        "vcard_uid": record.vcard_uid,
        "household_person_id": record.household_person_id,
        "source": record.source,
    }


def person_from_dict(payload: object) -> PersonRecord:
    if not isinstance(payload, dict):
        raise ValueError("person payload must be a mapping")
    for key in ("person_id", "display_name", "created_at", "updated_at"):
        if key not in payload:
            raise ValueError(f"person payload is missing key: {key!r}")
    return PersonRecord(
        person_id=payload["person_id"],
        display_name=payload["display_name"],
        created_at=_parse_dt(payload["created_at"], name="created_at"),
        updated_at=_parse_dt(payload["updated_at"], name="updated_at"),
        revision=payload.get("revision", 0),
        given_name=payload.get("given_name"),
        family_name=payload.get("family_name"),
        nicknames=tuple(payload.get("nicknames", ())),
        emails=tuple(payload.get("emails", ())),
        phones=tuple(payload.get("phones", ())),
        organization=payload.get("organization"),
        title=payload.get("title"),
        urls=tuple(payload.get("urls", ())),
        birthday=payload.get("birthday"),
        vcard_uid=payload.get("vcard_uid"),
        household_person_id=payload.get("household_person_id"),
        source=payload.get("source", "manual"),
    )


def note_to_dict(note: ApprovedNote) -> dict[str, Any]:
    return {
        "note_id": note.note_id,
        "person_id": note.person_id,
        "body": note.body,
        "created_at": _dt(note.created_at),
        "approved_at": _dt(note.approved_at),
        "approved_by": note.approved_by,
    }


def note_from_dict(payload: object) -> ApprovedNote:
    if not isinstance(payload, dict):
        raise ValueError("note payload must be a mapping")
    for key in ("note_id", "person_id", "body", "created_at", "approved_at", "approved_by"):
        if key not in payload:
            raise ValueError(f"note payload is missing key: {key!r}")
    return ApprovedNote(
        note_id=payload["note_id"],
        person_id=payload["person_id"],
        body=payload["body"],
        created_at=_parse_dt(payload["created_at"], name="created_at"),
        approved_at=_parse_dt(payload["approved_at"], name="approved_at"),
        approved_by=payload["approved_by"],
    )


def _normalized(value: str) -> str:
    return " ".join(value.casefold().split())


class PeopleStore:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        conn = self._connect()
        try:
            conn.executescript(_SCHEMA)
            conn.commit()
        finally:
            conn.close()

    @property
    def path(self) -> Path:
        return self._path

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self._path))

    @staticmethod
    def _save(conn: sqlite3.Connection, record: PersonRecord) -> None:
        conn.execute(
            "INSERT INTO contacts(person_id, display_name, vcard_uid, household_person_id, data) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(person_id) DO UPDATE SET "
            "display_name = excluded.display_name, vcard_uid = excluded.vcard_uid, "
            "household_person_id = excluded.household_person_id, data = excluded.data",
            (
                record.person_id,
                record.display_name,
                record.vcard_uid,
                record.household_person_id,
                json.dumps(person_to_dict(record)),
            ),
        )

    def save(self, record: PersonRecord) -> None:
        self.save_many((record,))

    def save_many(self, records: tuple[PersonRecord, ...]) -> None:
        with self._lock:
            conn = self._connect()
            try:
                with conn:
                    for record in records:
                        self._save(conn, record)
            finally:
                conn.close()

    def get(self, person_id: str) -> PersonRecord | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT data FROM contacts WHERE person_id = ?", (person_id,)
                ).fetchone()
            finally:
                conn.close()
        return person_from_dict(json.loads(row[0])) if row is not None else None

    def get_by_vcard_uid(self, uid: str) -> PersonRecord | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT data FROM contacts WHERE vcard_uid = ?", (uid,)
                ).fetchone()
            finally:
                conn.close()
        return person_from_dict(json.loads(row[0])) if row is not None else None

    def list(self) -> tuple[PersonRecord, ...]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT data FROM contacts").fetchall()
            finally:
                conn.close()
        return tuple(sorted(
            (person_from_dict(json.loads(row[0])) for row in rows),
            key=lambda record: (_normalized(record.display_name), record.person_id),
        ))

    def find_by_name(self, query: str) -> tuple[PersonRecord, ...]:
        normalized = _normalized(query)
        if not normalized:
            return ()
        exact: list[PersonRecord] = []
        partial: list[PersonRecord] = []
        for record in self.list():
            names = (record.display_name, record.given_name, record.family_name, *record.nicknames)
            normalized_names = {_normalized(name) for name in names if name is not None}
            if normalized in normalized_names:
                exact.append(record)
            elif any(normalized in name for name in normalized_names):
                partial.append(record)
        return tuple(exact or partial)

    def save_note(self, note: ApprovedNote) -> None:
        if self.get(note.person_id) is None:
            raise ValueError(f"unknown person: {note.person_id}")
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO contact_notes(note_id, person_id, created_at, data) VALUES (?, ?, ?, ?)",
                    (note.note_id, note.person_id, _dt(note.created_at), json.dumps(note_to_dict(note))),
                )
                conn.commit()
            finally:
                conn.close()

    def get_note(self, note_id: str) -> ApprovedNote | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT data FROM contact_notes WHERE note_id = ?", (note_id,)
                ).fetchone()
            finally:
                conn.close()
        return note_from_dict(json.loads(row[0])) if row is not None else None

    def notes_for(self, person_id: str) -> tuple[ApprovedNote, ...]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT data FROM contact_notes WHERE person_id = ? ORDER BY created_at, note_id",
                    (person_id,),
                ).fetchall()
            finally:
                conn.close()
        return tuple(note_from_dict(json.loads(row[0])) for row in rows)

    def close(self) -> None:
        pass


__all__ = [
    "PeopleStore", "note_from_dict", "note_to_dict", "person_from_dict", "person_to_dict",
]
