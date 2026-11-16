"""System diagnostics and backup/restore for the local web surface.

Diagnostics are a read-only snapshot of one installation's health: which
world is running, what the setup wizard has collected, and how many rules,
events, and models the runtime holds. Collection never touches the network
and never surfaces token material or file contents, so the System view can
render it on every open. The provider probe is the one deliberate exception:
it is a separate, user-invoked reachability check against the attached
Home Assistant states source.

Backup is honest about its boundary: a backup is a staged, manifest-backed
copy of the allowlisted installation files (`installation_file_names` -- setup
config, household declarations, enrolled devices, automations, durable
history, resources, ontology, admitted knowledge, and provider configuration).
Legacy plaintext provider tokens and unrecognized secret sidecars are omitted;
DPAPI ciphertext remains machine-bound. Restoring copies verified files back,
but rules, household, and enrollments load at boot, so the running process
keeps its in-memory state until a restart -- the restore response says so.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import os
import subprocess
import tempfile
import time
import stat
import re
import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from importlib.metadata import PackageNotFoundError, version as _package_version_lookup
from pathlib import Path

from ..core.domain import RuleStatus
from ..audit.unified_receipt import from_action_receipt, from_ledger_entry
from ..ipc.named_pipe import installation_id_for_data_dir
from ..models import ModelState
from .installation_files import installation_file_names, is_installation_file_name
from .setup_service import _ENROLLED_FILENAME, load_enrolled_sidecar

_ONE_SECOND = timedelta(seconds=1)
_RECEIPT_EXPORT_LIMIT = 20
_BACKUP_MANIFEST_NAME = "manifest.json"
_BACKUP_SCHEMA_VERSION = "haven-backup-1"
_BACKUP_MAX_FILE_BYTES = 256 * 1024 * 1024
_LEGACY_SECRET_FILES = frozenset({"ha_token.txt"})


def _copy_file(source: Path, destination: Path) -> None:
    # CopyFile2 otherwise rejects deeply nested local product backups even
    # when Python successfully created their directories.
    def native(path):
        value = str(path.absolute())
        if os.name != "nt" or value.startswith("\\\\?\\"):
            return value
        if value.startswith("\\\\"):
            return "\\\\?\\UNC\\" + value[2:]
        return "\\\\?\\" + value
    shutil.copy2(native(source), native(destination))


def _package_version() -> str | None:
    try:
        return _package_version_lookup("haven-household")
    except PackageNotFoundError:
        return None


def _git_commit(repo_root: Path) -> str | None:
    """Best-effort only: a packaged/non-git install has no `.git` to ask,
    and that is not a diagnostic failure worth surfacing as one."""

    manifest = repo_root / "bundle-manifest.json"
    if manifest.is_file():
        try:
            commit = json.loads(manifest.read_text(encoding="utf-8"))["source_commit"]
            return commit if isinstance(commit, str) and re.fullmatch(r"[a-f0-9]{40}", commit) else None
        except (OSError, ValueError, KeyError, TypeError):
            return None
    # A package nested inside a checkout must never inherit its parent's SHA.
    if not (repo_root / ".git").exists():
        return None
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


class SystemDiagnostics:
    """Collects the diagnostics payload for one ``HavenWebServer``."""

    def __init__(self, *, server, provider_health_listener=None) -> None:
        self._server = server
        self._provider_health_listener = provider_health_listener

    def collect(self) -> dict:
        server = self._server
        director = server.director
        setup = server.setup
        status = setup.status()
        rules = director.store.state.rules
        now = director._clock()  # private clock: the director owns its time base
        schedule_rows = director.scheduler.status(
            rules, world=director.world.observe(now), now=now
        )
        enrolled = load_enrolled_sidecar(server.setup_store.path.parent / _ENROLLED_FILENAME)
        records = server.models.list_models()
        claim_counts = server.claims.count_by_state()
        return {
            "ok": True,
            "diagnostics": {
                "data_dir": str(server.setup_store.path.parent),
                "config_error": status.get("config_error"),
                "world": {
                    "mode": (
                        "demo"
                        if director.house is not None
                        else "home_assistant"
                        if director.ha_states_source is not None
                        else "local"
                    )
                },
                "provider": status["setup"]["provider"],
                "household": {
                    "people": len(setup.household.people),
                    "contexts": len(setup.household.contexts),
                },
                "devices": {
                    "enrolled": len(enrolled.manifests),
                    "registered": len(tuple(director.registry.all_devices())),
                },
                "rules": {
                    "total": len(rules),
                    "approved": sum(1 for rule in rules if rule.status is RuleStatus.APPROVED),
                    "proposed": sum(1 for rule in rules if rule.status is RuleStatus.PROPOSED),
                },
                "scheduler": {
                    "entries": len(schedule_rows),
                    "enabled": sum(1 for row in schedule_rows if row.enabled),
                },
                "events": len(director.store.events),
                "knowledge": {
                    "total": sum(claim_counts.values()),
                    "current": sum(
                        count for state, count in claim_counts.items()
                        if state not in ("stale", "unavailable")
                    ),
                    "disputed": claim_counts.get("disputed", 0),
                    "stale": claim_counts.get("stale", 0),
                    "by_state": claim_counts,
                },
                "models": {
                    "registered": len(records),
                    "loaded": sum(1 for record in records if record.state is ModelState.LOADED),
                    "assigned_roles": sum(
                        1 for model_id in server.models.assignments().values() if model_id
                    ),
                },
                "voice": {
                    "enabled": director.voice_enabled,
                    "state": director.voice.to_dict()["state"],
                },
                "uptime_seconds": time.monotonic() - server._started_monotonic,
            },
        }

    def receipts(self) -> dict:
        """Private owner view, separate from the shareable support projection."""
        from ..core.domain import RoleTier

        server = self._server
        if not server.director.has_declared_owner or server.identity.current_principal().role_tier is not RoleTier.OWNER:
            return {"ok": False, "error": "owner_required"}
        if server.director.household_id not in server.identity.visible_scope_ids():
            return {"ok": False, "error": "scope_denied"}
        home = [from_action_receipt(row).to_dict() for row in getattr(server.director, "receipts", ())]
        resource = [from_ledger_entry(row, domain="resource").to_dict()
                    for row in server.action_ledger.list_by_household(
                        server.director.household_id, limit=_RECEIPT_EXPORT_LIMIT)]
        rows = sorted(home + resource, key=lambda row: row.get("recorded_at", ""), reverse=True)
        return {"ok": True, "unified_receipts": rows[:_RECEIPT_EXPORT_LIMIT]}

    def export(self) -> dict:
        """Allowlisted support summary. Local visibility is not export consent.

        Never serialize IDs, paths, endpoint/config strings, assignments or
        receipt fields. The separate owner receipts view retains local detail.
        Unknown fields and future domain additions are omitted by construction.
        """
        base = self.collect()["diagnostics"]

        def count(value):
            return min(value, 2**31 - 1) if type(value) is int and value >= 0 else 0

        def counts(section, keys):
            row = base.get(section, {})
            return {key: count(row.get(key)) for key in keys}

        mode = base.get("world", {}).get("mode")
        mode = mode if mode in {"local", "demo", "home_assistant"} else "unknown"
        version = _package_version()
        if not isinstance(version, str) or not re.fullmatch(r"[0-9]+(?:[.][0-9]+){1,3}(?:[-+][A-Za-z0-9.]+)?", version):
            version = None
        commit = _git_commit(Path(__file__).resolve().parents[2])
        if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40,64}", commit):
            commit = None
        receipts = self.receipts().get("unified_receipts", [])
        summary = {"total": len(receipts), "executed": 0, "failed": 0, "not_executed": 0}
        for row in receipts:
            key = "executed" if row.get("execution_success") is True else (
                "failed" if row.get("execution_success") is False else "not_executed")
            summary[key] += 1
        try:
            incidents = self._server.faults.summary()
        except (OSError, ValueError, KeyError, TypeError):
            from ..faults import public_failure
            return public_failure({"ok": False, "error": "export_redaction_failed"}, "system.diagnostics.export")
        return {"ok": True, "export": {
            "schema_version": 2,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": version, "commit": commit,
            "diagnostics": {
                "world": {"mode": mode},
                "config_valid": base.get("config_error") is None,
                "provider": {"configured": base.get("provider", {}).get("configured") is True},
                "household": counts("household", ("people", "contexts")),
                "devices": counts("devices", ("enrolled", "registered")),
                "rules": counts("rules", ("total", "approved", "proposed")),
                "scheduler": counts("scheduler", ("entries", "enabled")),
                "events": count(base.get("events")),
                "knowledge": counts("knowledge", ("total", "current", "disputed", "stale")),
                "models": counts("models", ("registered", "loaded", "assigned_roles")),
                "voice": {"enabled": base.get("voice", {}).get("enabled") is True},
            },
            "receipt_summary": summary,
            "error_schema_version": 1,
            "incidents": incidents,
            "event_channel": "reported client-side only",
        }}

    def probe_provider(self) -> dict:
        source = self._server.director.ha_states_source
        if source is None:
            return {"ok": False, "error": "no provider attached"}
        try:
            states = source.fetch_states()
        except Exception as exc:
            if self._provider_health_listener is not None:
                try:
                    self._provider_health_listener(
                        provider_id="home_assistant",
                        reachable=False,
                        detail=f"{type(exc).__name__}: {exc}",
                        occurred_at=datetime.now(timezone.utc),
                    )
                except Exception:
                    pass
            from ..faults import public_failure
            failure = public_failure({"ok": False, "error": "provider_unavailable", "detail": str(exc)},
                                     "providers.probe", journal=self._server.faults)
            return {"ok": True, "reachable": False, "detail": failure["fault"]["message"], "fault": failure["fault"]}

        if self._provider_health_listener is not None:
            try:
                self._provider_health_listener(
                    provider_id="home_assistant",
                    reachable=True,
                    detail=f"{len(states)} states fetched",
                    occurred_at=datetime.now(timezone.utc),
                )
            except Exception:
                pass
        return {"ok": True, "reachable": True, "detail": f"{len(states)} states fetched"}


class BackupManager:
    """Creates verified snapshots and restores them through a safe staging path.

    A backup is first built in a hidden staging directory, then published by
    one rename only after its manifest and SHA-256 digests are complete.  A
    restore validates every member and digest before it touches live data,
    copies into a second staging directory, and keeps a rollback copy while
    committing the files.  This is still a file-level snapshot (SQLite files
    are not quiesced), so the manifest is explicit about that boundary.
    """

    def __init__(
        self,
        *,
        data_dir: Path,
        audit_sink: Callable[[str, str, str], None] | None = None,
    ) -> None:
        self._data_dir = Path(data_dir)
        self._audit_sink = audit_sink

    def _audit(self, operation: str, backup_id: str, phase: str) -> None:
        if self._audit_sink is not None:
            self._audit_sink(operation, backup_id, phase)

    def create(self) -> dict:
        now = datetime.now(timezone.utc)
        # Second-resolution ids collide when two backups land in the same
        # second; bump forward to the next free stamp instead of failing.
        while True:
            backup_id = now.strftime("%Y%m%dT%H%M%SZ")
            target = self._backups_dir() / backup_id
            if not target.exists():
                break
            now += _ONE_SECOND
        self._audit("backup.create", backup_id, "started")
        staging: Path | None = None
        try:
            backups_dir = self._backups_dir(create=True)
            staging = Path(tempfile.mkdtemp(prefix=f".{backup_id}.", dir=str(backups_dir)))
            file_records: dict[str, dict[str, int | str]] = {}
            excluded_secret_types = {
                "legacy_plaintext_provider_token": [],
                "unrecognized_provider_secret_sidecar": [],
            }
            for name in installation_file_names(self._data_dir):
                source = self._data_dir / name
                if not source.exists():
                    continue
                if source.is_symlink() or not source.is_file():
                    raise ValueError(f"backup source is not a regular file: {name}")
                if name in _LEGACY_SECRET_FILES:
                    excluded_secret_types["legacy_plaintext_provider_token"].append(name)
                    continue
                if name.endswith("_secrets.json") and not _safe_secret_reference_sidecar(source):
                    excluded_secret_types["unrecognized_provider_secret_sidecar"].append(name)
                    continue
                destination = staging / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
                file_records[name] = _file_record(destination)

            manifest = {
                "schema_version": _BACKUP_SCHEMA_VERSION,
                "product_schema": "haven-installation-files-1",
                "created_at": now.isoformat(),
                "origin_installation_id": installation_id_for_data_dir(self._data_dir),
                "snapshot_mode": "file_level_non_quiesced",
                "included_files": file_records,
                "excluded_secret_types": {
                    key: sorted(value) for key, value in excluded_secret_types.items() if value
                },
                "redaction_policy": {
                    "plaintext_credentials": "excluded",
                    "dpapi_credential_store": "encrypted_machine_bound_ciphertext_retained",
                    "provider_secret_sidecars": "credential_references_only",
                },
                "restore_policy": {
                    "validation": "allowlist_and_sha256_before_live_write",
                    "failure_behavior": "preserve_live_data_and_rollback_partial_commit",
                    "restart_required": True,
                    "machine_bound_credentials": "reconnect_may_be_required_on_another_machine",
                },
            }
            _write_json(staging / _BACKUP_MANIFEST_NAME, manifest)
            os.replace(staging, target)
        except Exception:
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)
            self._audit("backup.create", backup_id, "failed")
            raise
        self._audit("backup.create", backup_id, "completed")

        return {
            "id": backup_id,
            "created_at": now.isoformat(),
            "files": sorted(file_records),
            "manifest": manifest,
        }

    def list(self) -> dict:
        backups_dir = self._backups_dir()
        if not backups_dir.is_dir():
            return {"backups": []}
        entries = []
        for entry in backups_dir.iterdir():
            if entry.is_symlink() or not entry.is_dir():
                continue
            created_at = datetime.fromtimestamp(entry.stat().st_mtime, tz=timezone.utc)
            entries.append(
                {
                    "id": entry.name,
                    "files": _listed_backup_files(entry),
                    "created_at": created_at.isoformat(),
                }
            )
        entries.sort(key=lambda item: item["id"], reverse=True)
        return {"backups": entries}

    def restore(self, backup_id: str) -> dict:
        """Copy a backup's files back over the data-dir sidecars.

        The copy is real, but the boundary is stated plainly: rules,
        household declarations, and enrollments load at boot, so the running
        process keeps its in-memory state until a restart. Only preferences
        and the provider config, which the setup service rereads, take effect
        immediately.
        """

        source = self._require_backup_dir(backup_id)
        self._audit("backup.restore", backup_id, "started")
        staging: Path | None = None
        rollback: Path | None = None
        try:
            records, verification = _validate_backup(source)
            staging = Path(tempfile.mkdtemp(prefix=".restore.", dir=str(self._data_dir)))
            rollback = Path(
                tempfile.mkdtemp(prefix=".restore-rollback.", dir=str(self._data_dir))
            )
            restored = sorted(records)
            existing: list[str] = []
            # Validate and stage every member before the first live write.
            for name, record in records.items():
                candidate = source / name
                _validate_regular_member(candidate, name)
                staged = staging / name
                staged.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(candidate, staged)
                _verify_file_record(staged, record, name)

                destination = self._data_dir / name
                _check_member_parents(self._data_dir, name)
                if destination.is_symlink() or destination.exists() and not destination.is_file():
                    raise ValueError(f"restore destination is not a regular file: {name}")
                if destination.exists():
                    (rollback / name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(destination, rollback / name)
                    existing.append(name)

            committed: list[str] = []
            try:
                for name in restored:
                    _check_member_parents(self._data_dir, name)
                    (self._data_dir / name).parent.mkdir(parents=True, exist_ok=True)
                    committed.append(name)
                    shutil.copy2(staging / name, self._data_dir / name)
            except Exception:
                _rollback_restore(self._data_dir, rollback, restored, existing, committed)
                raise
        except Exception:
            self._audit("backup.restore", backup_id, "failed")
            raise
        finally:
            if staging is not None:
                shutil.rmtree(staging, ignore_errors=True)
            if rollback is not None:
                shutil.rmtree(rollback, ignore_errors=True)
        self._audit("backup.restore", backup_id, "completed")
        return {
            "restored": restored,
            "restart_required": True,
            "verification": verification,
        }

    def delete(self, backup_id: str) -> dict:
        target = self._require_backup_dir(backup_id)
        self._audit("backup.delete", backup_id, "started")
        try:
            shutil.rmtree(target)
        except Exception:
            self._audit("backup.delete", backup_id, "failed")
            raise
        self._audit("backup.delete", backup_id, "completed")
        return {"deleted": backup_id}

    def _backups_dir(self, *, create: bool = False) -> Path:
        root = self._data_dir / "backups"
        if root.is_symlink():
            raise ValueError("backup root must not be a symlink")
        if root.exists() and not root.is_dir():
            raise ValueError("backup root must be a directory")
        if create:
            root.mkdir(parents=True, exist_ok=True)
        return root

    def _require_backup_dir(self, backup_id: str) -> Path:
        if not isinstance(backup_id, str) or not backup_id:
            raise ValueError("unknown backup")
        # A backup id is one path component: anything with a separator, an
        # absolute path, or a dot-segment escapes the backups root.
        if backup_id in (".", "..") or Path(backup_id).name != backup_id:
            raise ValueError("unknown backup")
        target = self._backups_dir() / backup_id
        if target.is_symlink() or not target.is_dir():
            raise ValueError("unknown backup")
        return target


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_record(path: Path) -> dict[str, int | str]:
    size = path.stat().st_size
    if size > _BACKUP_MAX_FILE_BYTES:
        raise ValueError(f"backup file exceeds size limit: {path.name}")
    return {"size": size, "sha256": _sha256(path)}


def _safe_secret_reference_sidecar(path: Path) -> bool:
    """Accept only provider sidecars that contain credential references.

    Older installations may have a provider secret sidecar written before
    the DPAPI split.  Such a file is omitted from a new backup rather than
    copied as if it were safe.
    """

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    if not isinstance(payload, dict) or not payload:
        return False
    for value in payload.values():
        if not isinstance(value, dict):
            return False
        credential_id = value.get("credential_id")
        if not isinstance(credential_id, str) or not credential_id.strip() or set(value) - {"credential_id"}:
            return False
    return True


def _is_link(path: Path) -> bool:
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _check_member_parents(root: Path, name: str) -> None:
    if not is_installation_file_name(name):
        raise ValueError("unrecognized installation member")
    current = root
    for part in [None, *name.split("/")[:-1]]:
        if part is not None:
            current = current / part
        if current.exists() or current.is_symlink():
            if _is_link(current) or not current.is_dir():
                raise ValueError("installation member parent is not a plain directory")


def _backup_members(root: Path) -> set[str]:
    members: set[str] = set()
    def visit(directory: Path) -> None:
        for path in directory.iterdir():
            name = path.relative_to(root).as_posix()
            if _is_link(path):
                raise ValueError("backup contains an unsupported link")
            if path.is_dir():
                if not is_installation_file_name(name + "/member"):
                    raise ValueError("backup member is not a regular file or allowed state directory")
                visit(path)
            elif name != _BACKUP_MANIFEST_NAME:
                _validate_regular_member(path, name)
                members.add(name)
    visit(root)
    return members


def _validate_regular_member(path: Path, name: str) -> None:
    if not is_installation_file_name(name):
        raise ValueError(f"backup members do not match the installation contract (unrecognized file): {name}")
    if _is_link(path) or not path.is_file():
        raise ValueError(f"backup member is not a regular file: {name}")
    if path.stat().st_size > _BACKUP_MAX_FILE_BYTES:
        raise ValueError(f"backup file exceeds size limit: {name}")


def _validate_backup(source: Path) -> tuple[dict[str, dict[str, int | str]], str]:
    manifest_path = source / _BACKUP_MANIFEST_NAME
    if not manifest_path.exists():
        records: dict[str, dict[str, int | str]] = {}
        for name in _backup_members(source):
            records[name] = {}
        return records, "legacy-allowlisted"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("backup manifest is not a regular file")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("backup manifest is invalid") from exc
    if not isinstance(manifest, dict) or manifest.get("schema_version") != _BACKUP_SCHEMA_VERSION:
        raise ValueError("unsupported backup manifest")
    raw_records = manifest.get("included_files")
    if not isinstance(raw_records, dict):
        raise ValueError("backup manifest files are invalid")
    records: dict[str, dict[str, int | str]] = {}
    for raw_name, raw_record in raw_records.items():
        if not isinstance(raw_name, str) or not is_installation_file_name(raw_name):
            raise ValueError("backup manifest contains an unrecognized file")
        if not isinstance(raw_record, dict):
            raise ValueError(f"backup manifest record is invalid: {raw_name}")
        size = raw_record.get("size")
        digest = raw_record.get("sha256")
        if not isinstance(size, int) or size < 0 or size > _BACKUP_MAX_FILE_BYTES:
            raise ValueError(f"backup manifest size is invalid: {raw_name}")
        if not isinstance(digest, str) or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError(f"backup manifest digest is invalid: {raw_name}")
        records[raw_name] = {"size": size, "sha256": digest}
    members = _backup_members(source)
    if members != set(records):
        raise ValueError("backup members do not match the manifest")
    for name in records:
        _validate_regular_member(source / name, name)
    return records, "verified-sha256"


def _verify_file_record(path: Path, record: dict[str, int | str], name: str) -> None:
    if not record:
        return
    actual = _file_record(path)
    if actual != record:
        raise ValueError(f"backup digest mismatch: {name}")


def _rollback_restore(
    data_dir: Path,
    rollback: Path,
    restored: list[str],
    existing: list[str],
    committed: list[str],
) -> None:
    for name in committed:
        destination = data_dir / name
        if name in existing:
            shutil.copy2(rollback / name, destination)
        else:
            try:
                destination.unlink()
            except FileNotFoundError:
                pass


def _listed_backup_files(entry: Path) -> list[str]:
    manifest_path = entry / _BACKUP_MANIFEST_NAME
    if manifest_path.is_file() and not manifest_path.is_symlink():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            files = manifest.get("included_files") if isinstance(manifest, dict) else None
            if isinstance(files, dict):
                return sorted(name for name in files if isinstance(name, str))
        except (OSError, UnicodeDecodeError, ValueError):
            pass
    return sorted(
        child.name
        for child in entry.iterdir()
        if child.is_file() and not child.is_symlink() and child.name != _BACKUP_MANIFEST_NAME
    )


__all__ = ["BackupManager", "SystemDiagnostics"]
