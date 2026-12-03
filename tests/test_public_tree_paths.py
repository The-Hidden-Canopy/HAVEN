"""Shipped docs and source carry no local machine paths or links outside the repository.

docs/public-private-boundary.md keeps filesystem paths private. Plugin documentation
names its plugins and their contracts, but never a developer's checkout location.
"""

import re
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ("README.md", "TASKS.md", "docs", "haven", "native", "scripts")
TEXT_SUFFIXES = {".md", ".py", ".cs", ".xaml", ".js", ".html", ".css", ".json", ".ps1", ".bat", ".vbs", ".kt", ".txt"}
SKIPPED_DIRS = {"bin", "obj", "node_modules", "__pycache__", ".gradle", "build"}

MACHINE_PATH = re.compile(r"\b[A-Za-z]:[\\/](?:HiddenCanopy|Users[\\/](?!you\b|<))", re.IGNORECASE)
RELATIVE_LINK = re.compile(r"\]\((\.\./[^)\s]*)")


def _escapes_repo(path: Path, line: str) -> bool:
    for match in RELATIVE_LINK.finditer(line):
        target = match.group(1).split("#", 1)[0].split("?", 1)[0]
        if not (path.parent / target).resolve().is_relative_to(ROOT.resolve()):
            return True
    return False


def _shipped_files():
    for entry in SHIPPED:
        path = ROOT / entry
        if path.is_file():
            yield path
        elif path.is_dir():
            for directory, children, files in os.walk(path):
                children[:] = [name for name in children if name not in SKIPPED_DIRS and not name.startswith("bin-")]
                for name in files:
                    candidate = Path(directory) / name
                    if candidate.is_file() and candidate.suffix.lower() in TEXT_SUFFIXES:
                        yield candidate


def test_shipped_files_have_no_local_machine_paths_or_out_of_repo_links() -> None:
    offenders = []
    for path in _shipped_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            if MACHINE_PATH.search(line) or _escapes_repo(path, line):
                offenders.append(f"{path.relative_to(ROOT).as_posix()}:{number}")
    assert offenders == []


def test_relative_links_are_checked_against_the_actual_repository_boundary():
    nested = ROOT / "native" / "Haven.Desktop" / "README.md"
    assert not _escapes_repo(nested, "[guide](../../docs/private-windows-build.md)")
    assert _escapes_repo(nested, "[outside](../../../private.txt)")
    assert _escapes_repo(ROOT / "README.md", "[outside](../private.txt)")
