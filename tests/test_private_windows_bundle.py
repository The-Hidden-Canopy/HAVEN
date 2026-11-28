"""Source-level release gates for the private Windows bundle.

The real bundle build is Windows/.NET work, so these tests keep the sensitive
boundary and the launch contract reviewable in the normal Python suite too.
"""

from pathlib import Path
import shutil
import subprocess
import pytest


ROOT = Path(__file__).parents[1]


def test_private_builder_is_allowlisted_and_fails_closed_for_private_material():
    builder = (ROOT / "scripts" / "build_private_windows.ps1").read_text(encoding="utf-8")

    assert "Copy-Item -LiteralPath (Join-Path $sourceStage \"haven\")" in builder
    assert "Copy-Documentation (Join-Path $sourceStage \"docs\")" in builder
    assert "Copy-Item -LiteralPath (Join-Path $repoRoot \".codex-remote-attachments\")" not in builder
    assert "Copy-Item -LiteralPath (Join-Path $repoRoot \"tests\")" not in builder
    assert "site-packages" in builder
    assert "Assert-PrivateBundleBoundary" in builder
    assert "credentials\\.db" in builder
    assert "kernels?" in builder
    assert "model weights" in builder


def test_private_builder_requires_reviewed_head_and_stages_only_git_inputs():
    builder = (ROOT / "scripts" / "build_private_windows.ps1").read_text(encoding="utf-8")
    assert "[Parameter(Mandatory = $true)][string]$SourceCommit" in builder
    assert "status --porcelain=v1 --untracked-files=all -- @sourcePaths" in builder
    assert 'archive --format=zip "--output=$sourceZip" $SourceCommit -- @sourcePaths' in builder
    assert builder.index("if ($dirty.Count -ne 0)") < builder.index("Remove-Item -LiteralPath $outputPath -Recurse -Force")
    assert 'Join-Path $sourceStage "native\\Haven.Desktop\\Haven.Desktop.csproj"' in builder
    assert 'Join-Path $sourceStage "native\\Haven.Launcher\\Haven.Launcher.csproj"' in builder
    assert "source_commit = $SourceCommit" in builder
    assert '"-p:HavenPrivateIntegrationProps="' in builder
    assert '"--no-restore"' not in builder
    assert "Assert-PlainExistingChain $outputPath" in builder


def test_reviewed_source_preflight_refuses_dirty_inputs_without_building(tmp_path):
    pwsh = shutil.which("pwsh")
    git = shutil.which("git")
    if not pwsh or not git:
        pytest.skip("PowerShell and Git are needed for source-only fixture")
    root = tmp_path / "reviewed"
    root.mkdir()
    for name in ("scripts", "haven", "docs", "native"):
        (root / name).mkdir()
    builder = root / "scripts" / "build_private_windows.ps1"
    shutil.copyfile(ROOT / "scripts" / builder.name, builder)
    for name in ("haven/__init__.py", "docs/readme.md", "native/example.cs", "pyproject.toml",
                 "README.md", "LICENSE", "OPEN_CANOPY_CONTRACT.md"):
        (root / name).write_text("fixture\n", encoding="utf-8")
    (root / ".gitignore").write_text("obj/\n", encoding="utf-8")
    def run_git(*args):
        return subprocess.run([git, "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()
    run_git("init")
    run_git("add", ".")
    run_git("-c", "user.name=Fixture", "-c", "user.email=fixture@invalid.test", "commit", "-m", "reviewed source")
    pin = run_git("rev-parse", "HEAD")
    def preflight(sha=pin):
        return subprocess.run([pwsh, "-NoProfile", "-NonInteractive", "-File", str(builder),
            "-SourceCommit", sha, "-SourceCheckOnly"], capture_output=True, text=True, timeout=30)
    assert preflight().returncode == 0
    assert preflight("1234").returncode != 0
    assert preflight("0" * 40).returncode != 0
    dirty = root / "haven" / "untracked.py"
    dirty.write_text("fixture\n", encoding="utf-8")
    assert preflight().returncode != 0
    dirty.unlink()
    tracked = root / "haven" / "__init__.py"
    before = tracked.read_bytes()
    tracked.write_text("changed\n", encoding="utf-8")
    assert preflight().returncode != 0
    tracked.write_bytes(before)
    ignored = root / "native" / "obj" / "generated.cs"
    ignored.parent.mkdir()
    ignored.write_text("generated fixture\n", encoding="utf-8")
    assert preflight().returncode == 0
    assert not (root / "dist").exists()


def test_private_builder_does_not_accept_a_destination_outside_the_repository_dist_tree():
    builder = (ROOT / "scripts" / "build_private_windows.ps1").read_text(encoding="utf-8")

    assert "Refusing to use the repository root" in builder
    assert "The bundle destination must stay inside the repository's dist directory" in builder
    assert "Remove-Item -LiteralPath $outputPath -Recurse -Force" in builder
    assert "if (-not $Force)" in builder


def test_clickable_launcher_stays_outside_core_authority_and_uses_windowless_python():
    source = (ROOT / "native" / "Haven.Launcher" / "Program.cs").read_text(encoding="utf-8")

    assert '"runtime", "pythonw.exe"' in source
    assert '"native", "Haven.Desktop.exe"' in source
    assert 'UseShellExecute = false' in source
    assert 'CreateNoWindow = true' in source
    assert '"HAVEN_NATIVE_CLIENT"' in source
    assert '"HAVEN_SKIP_NATIVE_BUILD"' in source
    assert '"-ipc-token"' not in source
    assert '"haven.web"' not in source


def test_repository_launchers_have_a_headless_path_without_disabling_the_debug_surface():
    batch = (ROOT / "run-haven.bat").read_text(encoding="utf-8")
    vbs = (ROOT / "run-haven.vbs").read_text(encoding="utf-8")
    package_batch = (ROOT / "scripts" / "private-run-haven.bat").read_text(encoding="utf-8")

    assert "HAVEN_SKIP_NATIVE_BUILD" in batch
    assert "HAVEN_NATIVE_CLIENT" in batch
    assert "if /I \"%~1\"==\"--web\" goto LAUNCH_ATTACHED" in batch
    assert "pythonw.exe" in package_batch
    assert "Haven.Desktop.exe" in package_batch
    assert "shell.Run" in vbs and ", 0, False" in vbs


def test_native_project_no_longer_references_a_missing_publish_profile():
    project = (ROOT / "native" / "Haven.Desktop" / "Haven.Desktop.csproj").read_text(encoding="utf-8")

    assert "<PublishProfile>" not in project
    assert "<WindowsPackageType>None</WindowsPackageType>" in project
    assert "<WindowsAppSDKSelfContained>true</WindowsAppSDKSelfContained>" in project
