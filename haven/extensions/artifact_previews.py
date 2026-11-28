"""Owner-selected, metadata-only STRATA and Creator local feature operations.

Trusted bundled FeatureLifecycle modules, not Hub Export Consumers. Input is
explicit inline bytes; no path reads, imports, network, process, scene loading,
or project mutation. The host supplies current principal/scope at invocation.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
import shlex

from .features import FeatureServiceCatalog
from .lifecycle import BundledFeatureRelease, FeatureLifecycleError

MAX_ARTIFACT_BYTES = 384 * 1024
MAX_BASE64_CHARS = 4 * ((MAX_ARTIFACT_BYTES + 2) // 3)
MAX_DEPTH = 32
MAX_NODES = 32768
MAX_RECORDS = 4096
MAX_UINT64 = (1 << 64) - 1
STRATA_KINDS = ("strata-manifest", "strata-scene", "strata-citations", "strata-provenance")
CREATOR_KINDS = ("cartographer-project", "cartographer-prepared", "vanta-project")
_SHA256 = re.compile(r"[a-f0-9]{64}\Z")


def _invalid() -> FeatureLifecycleError:
    return FeatureLifecycleError("artifact_invalid", "Selected artifact is not valid for the requested preview.")


def _unsupported() -> FeatureLifecycleError:
    return FeatureLifecycleError("artifact_unsupported", "Selected artifact format or version is outside the supported preview.")


def _large() -> FeatureLifecycleError:
    return FeatureLifecycleError("artifact_too_large", "Selected artifact exceeds the bounded 384 KiB preview or record limit.")


def _digest(value) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise _invalid()
    return value


def _uint(value, lower=0, upper=MAX_UINT64) -> int:
    if type(value) is not int or not lower <= value <= upper:
        raise _invalid()
    return value


def _text(value) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise _invalid()
    return value


def _object(value) -> dict:
    if not isinstance(value, dict):
        raise _invalid()
    return value


def _records(value) -> list:
    if not isinstance(value, list) or len(value) > MAX_RECORDS:
        if isinstance(value, list):
            raise _large()
        raise _invalid()
    for item in value:
        _object(item)
    return value


def _decode(artifact_b64: str) -> bytes:
    if not isinstance(artifact_b64, str) or not artifact_b64:
        raise _invalid()
    if len(artifact_b64) > MAX_BASE64_CHARS:
        raise _large()
    try:
        raw = base64.b64decode(artifact_b64, validate=True)
    except (ValueError, binascii.Error):
        raise _invalid() from None
    if len(raw) > MAX_ARTIFACT_BYTES:
        raise _large()
    if not raw:
        raise _invalid()
    return raw


def _utf8(raw: bytes) -> str:
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeError:
        raise _invalid() from None


def _bounded_json(raw: bytes) -> dict:
    text = _utf8(raw)
    # Bound nesting before the parser traverses it. Quoted braces are not syntax.
    in_string = escaped = False
    depth = 0
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise _large()
        elif char in "]}":
            depth -= 1
            if depth < 0:
                raise _invalid()
    if depth or in_string:
        raise _invalid()

    def unique(pairs):
        result = {}
        for key, entry in pairs:
            if key in result:
                raise _invalid()
            result[key] = entry
        return result

    def bounded_int(token):
        if len(token.lstrip("-")) > 20:
            raise _large()
        return int(token)

    def finite_float(token):
        value = float(token)
        if not math.isfinite(value):
            raise _invalid()
        return value

    def invalid_constant(_token):
        raise _invalid()

    try:
        result = _object(json.loads(text, object_pairs_hook=unique,
            parse_int=bounded_int, parse_float=finite_float, parse_constant=invalid_constant))
    except FeatureLifecycleError:
        raise
    except (ValueError, RecursionError, OverflowError):
        raise _invalid() from None
    stack = [result]
    visited = 0
    while stack:
        value = stack.pop()
        visited += 1
        if visited > MAX_NODES:
            raise _large()
        if isinstance(value, dict):
            if len(value) > MAX_RECORDS:
                raise _large()
            stack.extend(value.values())
        elif isinstance(value, list):
            if len(value) > MAX_RECORDS:
                raise _large()
            stack.extend(value)
    return result


def _strata_version(value) -> None:
    version = _object(value)
    if type(version.get("major")) is not int or type(version.get("minor")) is not int:
        raise _invalid()
    if version != {"major": 1, "minor": 0}:
        raise _unsupported()


def _strata_manifest(raw: bytes) -> dict:
    doc = _bounded_json(raw)
    _strata_version(doc.get("format"))
    for key in ("project_id", "title", "default_branch", "default_time"):
        _text(doc.get(key))
    if doc.get("database") != "project.db":
        raise _unsupported()
    crs = _object(doc.get("canonical_crs"))
    _object(doc.get("local_origin"))
    return {"format_major": 1, "format_minor": 0,
            "project_title_present": True, "canonical_crs_declared": bool(crs),
            "local_origin_declared": True, "default_branch_declared": True,
            "default_time_declared": True, "database_name_supported": True,
            "validation": "manifest_metadata_only", "database_inspected": False}


def _strata_scene(raw: bytes) -> dict:
    doc = _bounded_json(raw)
    _strata_version(doc.get("format"))
    for key in ("project_id", "project_title", "branch", "time"):
        _text(doc.get(key))
    if type(doc.get("seed")) is not int:
        raise _invalid()
    compiler = _object(doc.get("compiler"))
    if compiler.get("name") != "strata-python" or compiler.get("version") != "0.1.0":
        raise _unsupported()
    entities = _records(doc.get("entities"))
    assertions = _records(doc.get("assertions"))
    geometry_count = 0
    for item in entities:
        _object(item.get("entity"))
        _object(item.get("state"))
        if "geometry" not in item:
            raise _invalid()
        if item["geometry"] is not None:
            _object(item["geometry"])
            geometry_count += 1
    declared = _digest(doc.get("root_hash"))
    # The actual STRATA SceneCompiler hashes this exact canonical payload.
    payload = dict(doc)
    del payload["root_hash"]
    try:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True, allow_nan=False).encode("utf-8")
    except (ValueError, UnicodeError, RecursionError):
        raise _invalid() from None
    if hashlib.sha256(canonical).hexdigest() != declared:
        raise FeatureLifecycleError("artifact_integrity_mismatch",
            "Selected STRATA scene does not match its declared root digest.")
    return {"format_major": 1, "format_minor": 0, "scene_entity_entries": len(entities),
            "geometry_entries": geometry_count, "applied_assertion_entries": len(assertions),
            "root_hash": declared, "root_hash_verified": True,
            "validation": "canonical_scene_digest_only", "historical_truth_verified": False}


def _strata_citations(raw: bytes) -> dict:
    # SceneCompiler.write emits exactly this envelope. Its sources may carry
    # title, URI, metadata and project IDs; never return those values.
    doc = _bounded_json(raw)
    if set(doc) != {"project_id", "branch", "time", "sources"}:
        raise _invalid()
    project_id = _text(doc.get("project_id"))
    _text(doc.get("branch")); _text(doc.get("time"))
    rows = _records(doc.get("sources"))
    seen = set(); digest_count = 0
    for row in rows:
        key = _text(row.get("source_id"))
        if key in seen or row.get("project_id") != project_id:
            raise _invalid()
        seen.add(key)
        _text(row.get("title")); _text(row.get("source_kind"))
        _object(row.get("metadata"))
        if row.get("content_hash") is not None:
            _digest(row["content_hash"]); digest_count += 1
    return {"source_records": len(rows), "sources_with_declared_content_digest": digest_count,
            "validation": "selected_citation_metadata_only", "source_bytes_verified": False,
            "historical_truth_verified": False}


def _strata_provenance(raw: bytes) -> dict:
    doc = _bounded_json(raw)
    if set(doc) != {"project_id", "root_hash", "records"}:
        raise _invalid()
    project_id = _text(doc.get("project_id")); _digest(doc.get("root_hash"))
    rows = _records(doc.get("records")); seen = set(); output_count = 0
    for row in rows:
        key = _text(row.get("provenance_id"))
        if key in seen or row.get("project_id") != project_id:
            raise _invalid()
        seen.add(key)
        _text(row.get("operation")); _text(row.get("tool"))
        if not isinstance(row.get("inputs"), list) or len(row["inputs"]) > MAX_RECORDS:
            raise _invalid()
        _object(row.get("ai_model"))
        _digest(row.get("parameters_hash"))
        if row.get("output_hash") is not None:
            _digest(row["output_hash"]); output_count += 1
    return {"provenance_records": len(rows), "records_with_declared_output_digest": output_count,
            "scene_root_digest_declared": True, "scene_root_digest_verified": False,
            "validation": "selected_provenance_metadata_only", "historical_truth_verified": False}


def _lines(raw: bytes) -> list[str]:
    text = _utf8(raw)
    if "\x00" in text:
        raise _invalid()
    # C++ native writer line grammar; never interpret escaped project payloads,
    # paths, commands, or source content beyond quoted metadata records.
    result = text.splitlines()
    if len(result) > MAX_NODES:
        raise _large()
    return result


def _tokens(line: str) -> list[str]:
    try:
        fields = shlex.split(line, comments=False, posix=True)
    except ValueError:
        raise _invalid() from None
    if len(fields) > MAX_RECORDS:
        raise _large()
    return fields


def _uint_token(token: str, lower=0, upper=MAX_UINT64) -> int:
    if not re.fullmatch(r"[0-9]{1,20}", token):
        raise _invalid()
    return _uint(int(token), lower, upper)


def _tagged(line: str, tag: str, size: int) -> list[str]:
    fields = _tokens(line)
    if len(fields) != size or fields[0] != tag:
        raise _invalid()
    return fields


def _count_line(line: str, tag: str) -> int:
    fields = _tagged(line, tag, 2)
    count = _uint_token(fields[1])
    if count > MAX_RECORDS:
        raise _large()
    return count


def _cartographer_project(raw: bytes) -> dict:
    lines = _lines(raw)
    if len(lines) < 8 or lines[-1] != "END":
        raise _invalid()
    version = _uint_token(_tagged(lines[0], "CARTOGRAPHER_PROJECT", 2)[1])
    if not 34 <= version <= 41:
        raise _unsupported()
    if _tagged(lines[1], "AUTHORING", 4)[1:] != [
            "cartographer.authoring", "meters", "right_handed_y_up"]:
        raise _unsupported()
    _text(_tagged(lines[2], "SOURCE_NAMESPACE", 2)[1])
    _text(_tagged(lines[3], "NAME", 2)[1])
    revision = _uint_token(_tagged(lines[4], "REVISION", 2)[1])
    objects = _count_line(lines[5], "OBJECTS")
    mesh_index = 6 + objects
    if mesh_index >= len(lines) - 1:
        raise _invalid()
    for line in lines[6:mesh_index]:
        fields = _tokens(line)
        if len(fields) < 4 or fields[0] != "OBJECT":
            raise _invalid()
        _uint_token(fields[1], lower=1)
    declared_meshes = _count_line(lines[mesh_index], "MESHES")
    return {"project_format_version": version, "source_revision": revision,
            "object_records": objects, "declared_meshes": declared_meshes,
            "coordinate_contract": "meters_right_handed_y_up",
            "validation": "project_header_and_object_rows_only",
            "mesh_payload_validated": False, "project_authority_verified": False}


_PREPARED_SECTIONS = (
    ("PRODUCTS", "PRODUCT", "products"),
    ("ASSETS", "ASSET", "assets"),
    ("NODES", "NODE", "nodes"),
    ("MATERIAL_BINDINGS", "MATERIAL_BINDING", "material_bindings"),
    ("DEPENDENCIES", "DEPENDENCY", "dependencies"),
    ("CAPABILITIES", "CAPABILITY", "capabilities"),
    ("CORRESPONDENCES", "CORRESPONDENCE", "correspondences"),
)


def _cartographer_prepared(raw: bytes) -> dict:
    lines = _lines(raw)
    if len(lines) < 12 or lines[-1] != "END":
        raise _invalid()
    version = _uint_token(_tagged(lines[0], "CARTOGRAPHER_PREPARED_SCENE", 2)[1])
    if version != 1:
        raise _unsupported()
    source = _tagged(lines[1], "SOURCE", 4)
    _text(source[1])
    revision = _uint_token(source[2])
    source_digest = _digest(source[3])
    profile = _tagged(lines[2], "PROFILE", 3)
    _text(profile[1])
    profile_digest = _digest(profile[2])
    coordinates = _tagged(lines[3], "COORDINATES", 5)
    try:
        scale = float(coordinates[1])
    except ValueError:
        raise _invalid() from None
    if not math.isfinite(scale) or scale <= 0:
        raise _invalid()
    for field in coordinates[2:]:
        _uint_token(field, upper=255)
    counts = {}
    cursor = 4

    def section(header, record, name):
        nonlocal cursor
        if cursor >= len(lines) - 1:
            raise _invalid()
        count = _count_line(lines[cursor], header)
        cursor += 1
        if cursor + count > len(lines) - 1:
            raise _invalid()
        for line in lines[cursor:cursor + count]:
            fields = _tokens(line)
            if len(fields) < 2 or fields[0] != record:
                raise _invalid()
            if record == "PRODUCT":
                if len(fields) != 6:
                    raise _invalid()
                _uint_token(fields[2])
                _uint_token(fields[3], lower=1)
                _digest(fields[4])
            elif record == "EXTENSION_BINDING":
                if len(fields) != 4:
                    raise _invalid()
                _digest(fields[3])
        cursor += count
        counts[name] = count

    for header, record, name in _PREPARED_SECTIONS:
        section(header, record, name)
    if cursor < len(lines) - 1:
        section("EXTENSION_BINDINGS", "EXTENSION_BINDING", "extension_bindings")
    else:
        counts["extension_bindings"] = 0
    if cursor != len(lines) - 1:
        raise _invalid()
    return {"prepared_scene_version": version, "source_revision": revision,
            "source_digest_declared": source_digest, "profile_digest_declared": profile_digest,
            "record_counts": counts, "validation": "manifest_section_counts_only",
            "product_bytes_inspected": False, "consumer_admission_verified": False}


def _vanta_project(raw: bytes) -> dict:
    doc = _bounded_json(raw)
    if "project_format_version" not in doc:
        if type(doc.get("format")) is not int or doc["format"] != 1:
            raise _unsupported()
        world = doc
        version = 1
        editor_entities = None
    else:
        version = _uint(doc["project_format_version"], lower=2)
        if version > 41:
            raise _unsupported()
        if _uint(doc.get("engine_compatibility_version"), lower=1) != 1:
            raise _unsupported()
        _text(_object(doc.get("project")).get("name"))
        world = _object(doc.get("world"))
        _uint(world.get("snapshot_format_version"), lower=1)
        editor_entities = _records(_object(doc.get("editor")).get("entities"))
    _uint(world.get("seed"))
    revision = _uint(world.get("revision"))
    tick = _uint(world.get("tick"))
    entities = _records(world.get("entities"))
    assets = _records(doc["assets"]) if "assets" in doc else None
    evidence = doc.get("evidence")
    declared = None
    if evidence is not None:
        evidence = _object(evidence)
        declared = {"schema_version": _uint(evidence.get("schema_version"), lower=1),
                    "source_revision": _uint(evidence.get("source_revision")),
                    "target_revision": _uint(evidence.get("target_revision")),
                    "source_digest": _uint(evidence.get("source_digest")),
                    "target_digest": _uint(evidence.get("target_digest"))}
    return {"project_format_version": version, "world_revision": revision,
            "world_tick": tick, "world_entity_records": len(entities),
            "editor_entity_records": None if editor_entities is None else len(editor_entities),
            "asset_records": None if assets is None else len(assets),
            "evidence_declared": declared, "evidence_digest_verified": False,
            "validation": "serialized_metadata_only", "world_restore_verified": False}


_PARSERS = {"strata-manifest": _strata_manifest, "strata-scene": _strata_scene,
            "strata-citations": _strata_citations, "strata-provenance": _strata_provenance,
            "cartographer-project": _cartographer_project,
            "cartographer-prepared": _cartographer_prepared, "vanta-project": _vanta_project}


def _inspect(kinds, *, principal_id, scope_id, kind=None, artifact_b64=None):
    if any(not isinstance(x, str) or not x.strip() for x in (principal_id, scope_id)):
        raise FeatureLifecycleError("scope_denied", "Current host principal and scope are required.")
    if kind is None and artifact_b64 is None:
        return {"schema": "haven-artifact-preview.v1", "status": "no_artifact_selected",
                "supported_kinds": list(kinds), "max_artifact_bytes": MAX_ARTIFACT_BYTES}
    if not isinstance(kind, str) or kind not in kinds:
        raise _unsupported()
    raw = _decode(artifact_b64)
    summary = _PARSERS[kind](raw)
    return {"schema": "haven-artifact-preview.v1", "status": "inspected", "kind": kind,
            "artifact_bytes": len(raw), "artifact_byte_sha256": hashlib.sha256(raw).hexdigest(),
            "summary": summary, "local_read_only": True}


def strata_inspect(*, principal_id, scope_id, kind=None, artifact_b64=None):
    return _inspect(STRATA_KINDS, principal_id=principal_id, scope_id=scope_id,
                    kind=kind, artifact_b64=artifact_b64)


def creator_inspect(*, principal_id, scope_id, kind=None, artifact_b64=None):
    return _inspect(CREATOR_KINDS, principal_id=principal_id, scope_id=scope_id,
                    kind=kind, artifact_b64=artifact_b64)


class _ArtifactFeature:
    operation = ""

    def __init__(self):
        self._services = None

    def attach(self, *, services: FeatureServiceCatalog):
        self._services = services

    def health(self) -> bool:
        return self._services is not None and self._services.names == (self.operation,)

    def detach(self):
        self._services = None

    def run(self, command, *, kind=None, artifact_b64=None):
        if not self.health() or command != "inspect":
            raise FeatureLifecycleError("artifact_unavailable", "Artifact preview is not available.")
        return self._services.call(self.operation, kind=kind, artifact_b64=artifact_b64)


class StrataArtifactFeature(_ArtifactFeature):
    operation = "strata.inspect"


class CreatorArtifactFeature(_ArtifactFeature):
    operation = "creator.inspect"


def artifact_feature_releases() -> tuple[BundledFeatureRelease, ...]:
    """Explicit host opt-in only; importing this module registers nothing."""
    return (
        BundledFeatureRelease("haven.strata", "0.1.0", "STRATA artifact preview",
            StrataArtifactFeature, ("strata.inspect",), ("inspect",)),
        BundledFeatureRelease("haven.creator", "0.1.0", "Cartographer / VANTA Creator preview",
            CreatorArtifactFeature, ("creator.inspect",), ("inspect",)),
    )


def artifact_feature_operations() -> dict:
    return {"strata.inspect": strata_inspect, "creator.inspect": creator_inspect}
