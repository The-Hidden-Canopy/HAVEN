"""Adversarial tests for the local backup/recovery boundary."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import haven.web.diagnostics as diagnostics_module
from haven.web.diagnostics import BackupManager


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_verified_backup_preserves_current_nested_installation_state(tmp_path: Path) -> None:
    data = tmp_path / "data"
    names = ["desktop/settings.json", "marketplace-products/data/demo/value.json", "diagnostics/incidents.json"]
    for name in names:
        path = data / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original", encoding="utf-8")
    manager = BackupManager(data_dir=data)
    backup = manager.create()
    assert set(backup["files"]) == set(names)
    for name in names:
        (data / name).write_text("changed", encoding="utf-8")
    restored = manager.restore(backup["id"])
    assert restored["verification"] == "verified-sha256"
    assert all((data / name).read_text(encoding="utf-8") == "original" for name in names)


def test_nested_member_validator_refuses_path_aliases_and_unrecognized_roots() -> None:
    from haven.web.installation_files import is_installation_file_name
    assert is_installation_file_name("desktop/settings.json")
    for name in ["../desktop/settings.json", "desktop/../haven.json", "desktop//settings.json", "desktop\\settings.json", "desktop/settings.json:stream", "desktop/settings.json.", "outside/value.json"]:
        assert not is_installation_file_name(name)


def test_restore_rejects_linked_nested_destination_before_live_write(tmp_path: Path) -> None:
    data = tmp_path / "data"
    (data / "desktop").mkdir(parents=True)
    (data / "desktop/settings.json").write_text("original")
    manager = BackupManager(data_dir=data)
    backup = manager.create()
    (data / "desktop/settings.json").unlink()
    (data / "desktop").rmdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "settings.json").write_text("untouched")
    try:
        (data / "desktop").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlink privilege unavailable")
    with pytest.raises(ValueError, match="plain directory"):
        manager.restore(backup["id"])
    assert (outside / "settings.json").read_text() == "untouched"


def test_new_backup_has_manifest_digests_and_excludes_legacy_plaintext_secret(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "haven.json").write_text('{"voice_enabled":true}', encoding="utf-8")
    (data_dir / "ha_token.txt").write_text("do-not-copy", encoding="utf-8")

    backup = BackupManager(data_dir=data_dir).create()
    backup_dir = data_dir / "backups" / backup["id"]
    manifest = json.loads((backup_dir / "manifest.json").read_text(encoding="utf-8"))

    assert backup["files"] == ["haven.json"]
    assert not (backup_dir / "ha_token.txt").exists()
    assert manifest["schema_version"] == "haven-backup-1"
    assert manifest["included_files"]["haven.json"] == {
        "size": (data_dir / "haven.json").stat().st_size,
        "sha256": _digest(data_dir / "haven.json"),
    }
    assert manifest["excluded_secret_types"]["legacy_plaintext_provider_token"] == ["ha_token.txt"]


def test_restore_rejects_manifest_digest_tampering_without_touching_live_data(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    live = data_dir / "haven.json"
    live.write_text('{"voice_enabled":false}', encoding="utf-8")
    manager = BackupManager(data_dir=data_dir)
    backup = manager.create()
    backup_dir = data_dir / "backups" / backup["id"]
    (backup_dir / "haven.json").write_text('{"voice_enabled":true}', encoding="utf-8")

    with pytest.raises(ValueError, match="digest mismatch"):
        manager.restore(backup["id"])

    assert live.read_text(encoding="utf-8") == '{"voice_enabled":false}'


def test_restore_rejects_traversal_or_extra_members_before_live_write(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    live = data_dir / "haven.json"
    live.write_text("live", encoding="utf-8")
    manager = BackupManager(data_dir=data_dir)
    backup = manager.create()
    backup_dir = data_dir / "backups" / backup["id"]
    (backup_dir / "evil.txt").write_text("outside-contract", encoding="utf-8")

    with pytest.raises(ValueError, match="members do not match"):
        manager.restore(backup["id"])

    assert live.read_text(encoding="utf-8") == "live"


def test_restore_legacy_backup_is_allowlisted_and_does_not_follow_symlink(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    live = data_dir / "haven.json"
    live.write_text("live", encoding="utf-8")
    backup_dir = data_dir / "backups" / "legacy"
    backup_dir.mkdir(parents=True)
    (backup_dir / "haven.json").write_text("restored", encoding="utf-8")
    (backup_dir / "outside.txt").write_text("no", encoding="utf-8")

    with pytest.raises(ValueError, match="unrecognized file"):
        BackupManager(data_dir=data_dir).restore("legacy")

    assert live.read_text(encoding="utf-8") == "live"


def test_restore_fails_before_commit_when_a_member_is_a_directory(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    live = data_dir / "haven.json"
    live.write_text("live", encoding="utf-8")
    manager = BackupManager(data_dir=data_dir)
    backup = manager.create()
    backup_dir = data_dir / "backups" / backup["id"]
    manifest = json.loads((backup_dir / "manifest.json").read_text(encoding="utf-8"))
    (backup_dir / "haven.json").unlink()
    (backup_dir / "haven.json").mkdir()
    manifest["included_files"]["haven.json"]["size"] = 0
    manifest["included_files"]["haven.json"]["sha256"] = "0" * 64
    (backup_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="regular file"):
        manager.restore(backup["id"])

    assert live.read_text(encoding="utf-8") == "live"


def test_restore_rolls_back_already_committed_files_when_a_later_copy_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    live_haven = data_dir / "haven.json"
    live_tasks = data_dir / "tasks.db"
    live_haven.write_text("live-haven", encoding="utf-8")
    live_tasks.write_text("live-tasks", encoding="utf-8")
    manager = BackupManager(data_dir=data_dir)
    backup = manager.create()
    backup_dir = data_dir / "backups" / backup["id"]
    (backup_dir / "haven.json").write_text("restored-haven", encoding="utf-8")
    (backup_dir / "tasks.db").write_text("restored-tasks", encoding="utf-8")
    manifest = json.loads((backup_dir / "manifest.json").read_text(encoding="utf-8"))
    for name in ("haven.json", "tasks.db"):
        path = backup_dir / name
        manifest["included_files"][name] = {"size": path.stat().st_size, "sha256": _digest(path)}
    (backup_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    real_copy2 = diagnostics_module.shutil.copy2

    def fail_on_tasks(source, destination, *args, **kwargs):
        if Path(destination) == live_tasks:
            raise OSError("simulated live-file failure")
        return real_copy2(source, destination, *args, **kwargs)

    monkeypatch.setattr(diagnostics_module.shutil, "copy2", fail_on_tasks)
    with pytest.raises(OSError, match="simulated live-file failure"):
        manager.restore(backup["id"])

    assert live_haven.read_text(encoding="utf-8") == "live-haven"
    assert live_tasks.read_text(encoding="utf-8") == "live-tasks"


def test_backup_root_and_entries_never_follow_symlinks_outside_the_data_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    outside = tmp_path / "outside"
    data_dir.mkdir()
    outside.mkdir()
    (outside / "sentinel.txt").write_text("must survive", encoding="utf-8")
    try:
        (data_dir / "backups").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"directory symlinks unavailable on this Windows host: {exc}")

    manager = BackupManager(data_dir=data_dir)
    with pytest.raises(ValueError, match="backup root must not be a symlink"):
        manager.list()
    with pytest.raises(ValueError, match="backup root must not be a symlink"):
        manager.create()
    with pytest.raises(ValueError, match="backup root must not be a symlink"):
        manager.restore("outside")
    with pytest.raises(ValueError, match="backup root must not be a symlink"):
        manager.delete("outside")
    assert (outside / "sentinel.txt").read_text(encoding="utf-8") == "must survive"


def test_backup_listing_does_not_follow_a_manifest_symlink(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    manager = BackupManager(data_dir=data_dir)
    backup = manager.create()
    outside_manifest = tmp_path / "outside-manifest.json"
    outside_manifest.write_text(
        '{"included_files": {"haven.json": {"size": 1, "sha256": "external"}}}\n',
        encoding="utf-8",
    )
    manifest = data_dir / "backups" / backup["id"] / "manifest.json"
    manifest.unlink()
    try:
        manifest.symlink_to(outside_manifest)
    except OSError as exc:
        pytest.skip(f"file symlinks unavailable on this Windows host: {exc}")

    listed = manager.list()
    assert listed["backups"][0]["files"] == []
    with pytest.raises(ValueError, match="backup manifest is not a regular file"):
        manager.restore(backup["id"])


def test_backup_mutations_report_bounded_audit_phases_without_paths(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    events: list[tuple[str, str, str]] = []
    manager = BackupManager(
        data_dir=data_dir,
        audit_sink=lambda operation, backup_id, phase: events.append((operation, backup_id, phase)),
    )

    backup = manager.create()
    manager.restore(backup["id"])
    manager.delete(backup["id"])

    assert [(operation, phase) for operation, _backup_id, phase in events] == [
        ("backup.create", "started"),
        ("backup.create", "completed"),
        ("backup.restore", "started"),
        ("backup.restore", "completed"),
        ("backup.delete", "started"),
        ("backup.delete", "completed"),
    ]
    assert all(str(data_dir) not in backup_id for _operation, backup_id, _phase in events)


def test_invalid_backup_restore_reports_terminal_failure_audit(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    events: list[tuple[str, str, str]] = []
    manager = BackupManager(
        data_dir=data_dir,
        audit_sink=lambda operation, backup_id, phase: events.append((operation, backup_id, phase)),
    )

    backup = manager.create()
    manifest = data_dir / "backups" / backup["id"] / "manifest.json"
    manifest.write_text("{\"schema_version\": \"tampered\"}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unsupported backup manifest"):
        manager.restore(backup["id"])

    assert events[-2:] == [
        ("backup.restore", backup["id"], "started"),
        ("backup.restore", backup["id"], "failed"),
    ]
