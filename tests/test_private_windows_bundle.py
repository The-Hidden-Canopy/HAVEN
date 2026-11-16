"""Source-level release gates for the private Windows bundle.

The real bundle build is Windows/.NET work, so these tests keep the sensitive
boundary and the launch contract reviewable in the normal Python suite too.
"""

from pathlib import Path


ROOT = Path(__file__).parents[1]


def test_private_builder_is_allowlisted_and_fails_closed_for_private_material():
    builder = (ROOT / "scripts" / "build_private_windows.ps1").read_text(encoding="utf-8")

    assert "Copy-Item -LiteralPath (Join-Path $repoRoot \"haven\")" in builder
    assert "Copy-Documentation (Join-Path $repoRoot \"docs\")" in builder
    assert "Copy-Item -LiteralPath (Join-Path $repoRoot \".codex-remote-attachments\")" not in builder
    assert "Copy-Item -LiteralPath (Join-Path $repoRoot \"tests\")" not in builder
    assert "site-packages" in builder
    assert "Assert-PrivateBundleBoundary" in builder
    assert "credentials\\.db" in builder
    assert "kernels?" in builder
    assert "model weights" in builder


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
