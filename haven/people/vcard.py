"""RFC 6350 vCard 4.0 import and export using only the standard library."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from uuid import uuid4

from .models import PersonRecord

_PROPERTY = re.compile(r"^(?:(?P<group>[A-Za-z0-9-]+)\.)?(?P<name>[A-Za-z0-9-]+)(?:;.*)?$")


class VCardError(ValueError):
    pass


def _split_property(line: str) -> tuple[str, str]:
    quoted = False
    for index, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        elif char == ":" and not quoted:
            return line[:index], line[index + 1:]
    raise VCardError("vCard property has no value separator")


def _split_escaped(value: str, delimiter: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    escaped = False
    for char in value:
        if escaped:
            current.extend(("\\", char))
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == delimiter:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    if escaped:
        current.append("\\")
    parts.append("".join(current))
    return parts


def _unescape(value: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char == "\\" and index + 1 < len(value):
            index += 1
            escaped = value[index]
            result.append("\n" if escaped in "nN" else escaped)
        else:
            result.append(char)
        index += 1
    return "".join(result)


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\r", "\\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _unfold(text: str) -> list[str]:
    if "\x00" in text:
        raise VCardError("vCard contains a null byte")
    physical = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines: list[str] = []
    for line in physical:
        if line.startswith((" ", "\t")):
            if not lines:
                raise VCardError("vCard starts with a folded line")
            lines[-1] += line[1:]
        elif line:
            lines.append(line)
    return lines


def _cards(text: str) -> list[list[tuple[str, str]]]:
    cards: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] | None = None
    for line_number, line in enumerate(_unfold(text), start=1):
        upper = line.upper()
        if upper == "BEGIN:VCARD":
            if current is not None:
                raise VCardError(f"nested vCard at line {line_number}")
            current = []
            continue
        if upper == "END:VCARD":
            if current is None:
                raise VCardError(f"unexpected END:VCARD at line {line_number}")
            cards.append(current)
            current = None
            continue
        if current is None:
            raise VCardError(f"content outside a vCard at line {line_number}")
        left, value = _split_property(line)
        match = _PROPERTY.match(left)
        if match is None:
            raise VCardError(f"invalid vCard property at line {line_number}")
        current.append((match.group("name").upper(), value))
    if current is not None:
        raise VCardError("unterminated vCard")
    if not cards:
        raise VCardError("no vCards found")
    return cards


def _one(properties: dict[str, list[str]], name: str) -> str | None:
    values = properties.get(name, [])
    return _unescape(values[0]).strip() if values else None


def parse_vcards(text: str, *, now: datetime | None = None) -> tuple[PersonRecord, ...]:
    if not isinstance(text, str):
        raise VCardError("vCard input must be text")
    stamp = now or datetime.now(timezone.utc)
    people: list[PersonRecord] = []
    for card in _cards(text):
        properties: dict[str, list[str]] = {}
        for name, value in card:
            properties.setdefault(name, []).append(value)
        if _one(properties, "VERSION") != "4.0":
            raise VCardError("only vCard VERSION:4.0 is supported")
        display_name = _one(properties, "FN")
        if not display_name:
            raise VCardError("every vCard requires a non-empty FN property")
        name_parts = [_unescape(item).strip() for item in _split_escaped(properties.get("N", [""])[0], ";")]
        name_parts.extend([""] * (5 - len(name_parts)))
        nicknames = tuple(
            value
            for item in properties.get("NICKNAME", [])
            for value in (_unescape(part).strip() for part in _split_escaped(item, ","))
            if value
        )
        raw_organization = properties.get("ORG", [""])[0]
        organization = _unescape(_split_escaped(raw_organization, ";")[0]).strip()
        phones = tuple(
            value[4:] if value.casefold().startswith("tel:") else value
            for value in (
                _unescape(item).strip() for item in properties.get("TEL", [])
            ) if value
        )
        people.append(PersonRecord(
            person_id=f"person:{uuid4()}",
            display_name=display_name,
            given_name=name_parts[1] or None,
            family_name=name_parts[0] or None,
            nicknames=nicknames,
            emails=tuple(filter(None, (_unescape(item).strip() for item in properties.get("EMAIL", [])))),
            phones=phones,
            organization=organization or None,
            title=_one(properties, "TITLE") or None,
            urls=tuple(filter(None, (_unescape(item).strip() for item in properties.get("URL", [])))),
            birthday=_one(properties, "BDAY") or None,
            vcard_uid=_one(properties, "UID") or None,
            created_at=stamp,
            updated_at=stamp,
            source="vcard",
        ))
    return tuple(people)


def _fold(line: str) -> str:
    if len(line.encode("utf-8")) <= 75:
        return line
    chunks: list[str] = []
    current = ""
    limit = 75
    for char in line:
        if len((current + char).encode("utf-8")) > limit:
            chunks.append(current)
            current = " " + char
            limit = 75
        else:
            current += char
    chunks.append(current)
    return "\r\n".join(chunks)


def person_to_vcard(record: PersonRecord) -> str:
    uid = record.vcard_uid or f"urn:haven:{record.person_id}"
    name = (
        record.family_name or "", record.given_name or "", "", "", "",
    )
    lines = [
        "BEGIN:VCARD",
        "VERSION:4.0",
        f"UID:{_escape(uid)}",
        f"FN:{_escape(record.display_name)}",
        "N:" + ";".join(_escape(value) for value in name),
    ]
    if record.nicknames:
        lines.append("NICKNAME:" + ",".join(_escape(value) for value in record.nicknames))
    lines.extend(f"EMAIL:{_escape(value)}" for value in record.emails)
    lines.extend(f"TEL;VALUE=uri:tel:{_escape(value)}" for value in record.phones)
    if record.organization:
        lines.append(f"ORG:{_escape(record.organization)}")
    if record.title:
        lines.append(f"TITLE:{_escape(record.title)}")
    lines.extend(f"URL:{_escape(value)}" for value in record.urls)
    if record.birthday:
        lines.append(f"BDAY:{_escape(record.birthday)}")
    lines.append(f"REV:{record.updated_at.isoformat()}")
    lines.append("END:VCARD")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def people_to_vcards(records: tuple[PersonRecord, ...]) -> str:
    return "".join(person_to_vcard(record) for record in records)


__all__ = ["VCardError", "parse_vcards", "people_to_vcards", "person_to_vcard"]
