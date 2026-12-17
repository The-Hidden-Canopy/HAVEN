"""Local address-book records, separate from household authority and presence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


def _require_text(value: str, *, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _optional_text(value: str | None, *, name: str) -> str | None:
    if value is None:
        return None
    return _require_text(value, name=name)


def _require_aware(value: datetime, *, name: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return value


def _text_tuple(value: tuple[str, ...], *, name: str) -> tuple[str, ...]:
    values = tuple(value)
    for item in values:
        _require_text(item, name=name)
    return values


@dataclass(frozen=True)
class PersonRecord:
    person_id: str
    display_name: str
    created_at: datetime
    updated_at: datetime
    revision: int = 0
    given_name: str | None = None
    family_name: str | None = None
    nicknames: tuple[str, ...] = ()
    emails: tuple[str, ...] = ()
    phones: tuple[str, ...] = ()
    organization: str | None = None
    title: str | None = None
    urls: tuple[str, ...] = ()
    birthday: str | None = None
    vcard_uid: str | None = None
    household_person_id: str | None = None
    source: str = "manual"

    def __post_init__(self) -> None:
        object.__setattr__(self, "person_id", _require_text(self.person_id, name="person_id"))
        object.__setattr__(self, "display_name", _require_text(self.display_name, name="display_name"))
        _require_aware(self.created_at, name="created_at")
        _require_aware(self.updated_at, name="updated_at")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 0:
            raise ValueError("revision must be a non-negative integer")
        for field_name in (
            "given_name", "family_name", "organization", "title", "birthday",
            "vcard_uid", "household_person_id",
        ):
            object.__setattr__(
                self, field_name, _optional_text(getattr(self, field_name), name=field_name)
            )
        for field_name in ("nicknames", "emails", "phones", "urls"):
            object.__setattr__(
                self, field_name, _text_tuple(getattr(self, field_name), name=field_name)
            )
        object.__setattr__(self, "source", _require_text(self.source, name="source"))


@dataclass(frozen=True)
class ApprovedNote:
    note_id: str
    person_id: str
    body: str
    created_at: datetime
    approved_at: datetime
    approved_by: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "note_id", _require_text(self.note_id, name="note_id"))
        object.__setattr__(self, "person_id", _require_text(self.person_id, name="person_id"))
        object.__setattr__(self, "body", _require_text(self.body, name="body"))
        _require_aware(self.created_at, name="created_at")
        _require_aware(self.approved_at, name="approved_at")
        object.__setattr__(self, "approved_by", _require_text(self.approved_by, name="approved_by"))


__all__ = ["ApprovedNote", "PersonRecord"]
