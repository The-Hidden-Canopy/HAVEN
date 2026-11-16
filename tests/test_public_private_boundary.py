"""The public/private release boundary is a tested documentation contract."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

OWNER_PRIVATE_ARTIFACT_NAMES = (
    "HAVEN_Next_Phase_Engineering_Plan.docx",
    "HAVEN_Needs_You_Temporal_Home_Spec_REFRESHED.docx",
    "HAVEN_Marketplace_Docuseries.zip",
    "HAVEN_Gap_Closure_Docuseries_2026-10-14.zip",
)


def test_readme_points_new_users_to_public_guides_and_keeps_the_private_ledger_unlinked() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/getting-started.md" in readme
    assert "docs/operating-loop.md" in readme
    assert "docs/public-private-boundary.md" in readme
    assert "docs/gap-closure-2026-10-14.md" not in readme


def test_boundary_requires_owner_approval_and_keeps_private_data_local() -> None:
    boundary = (ROOT / "docs" / "public-private-boundary.md").read_text(encoding="utf-8")
    assert "owner has explicitly approved" in boundary
    assert "credentials" in boundary
    assert "raw receipts" in boundary
    assert "unpublished strategy" in boundary
    assert "uncommitted diffs" in boundary
    assert "must not infer public status" in boundary
    assert "uncommitted" in boundary
    assert "unpublished" in boundary


def test_release_control_files_have_no_merge_markers_or_private_ledger_details() -> None:
    ignore_rules = (ROOT / ".gitignore").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert not any(
        line.startswith(("<<<<<<<", "=======", ">>>>>>>"))
        for line in ignore_rules.splitlines()
    )
    assert ".codex-remote-attachments/" in ignore_rules
    assert "docs/gap-closure-*.md" in ignore_rules
    assert "/TASKS.md" in ignore_rules.splitlines()
    assert "docs/gap-closure-2026-10-14.md" not in readme


def test_public_source_surfaces_do_not_name_owner_private_artifacts() -> None:
    public_surfaces = (
        ROOT / "README.md",
        ROOT / "docs" / "qa" / "native-proof-loop.md",
        ROOT / "haven" / "attention" / "__init__.py",
        ROOT / "haven" / "web" / "server.py",
    )
    text = "\n".join(path.read_text(encoding="utf-8") for path in public_surfaces)
    for artifact_name in OWNER_PRIVATE_ARTIFACT_NAMES:
        assert artifact_name not in text
