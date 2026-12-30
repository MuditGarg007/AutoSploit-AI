"""M1 gate: runtime detection (the buildpack tier of the resolver ladder).

Pure, tmp_path only, zero Docker — same discipline as `test_resolver`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from autosploit_provisioner.build.detect import detect_runtime, has_known_runtime


@pytest.mark.parametrize(
    ("marker", "runtime"),
    [
        ("package.json", "node"),
        ("requirements.txt", "python"),
        ("pyproject.toml", "python"),
        ("Pipfile", "python"),
        ("go.mod", "go"),
        ("Cargo.toml", "rust"),
        ("Gemfile", "ruby"),
        ("composer.json", "php"),
        ("pom.xml", "java"),
        ("build.gradle", "java"),
        ("mix.exs", "elixir"),
        ("deno.json", "deno"),
    ],
)
def test_marker_file_detects_runtime(tmp_path: Path, marker: str, runtime: str) -> None:
    (tmp_path / marker).write_text("x\n")
    assert detect_runtime(tmp_path) == runtime
    assert has_known_runtime(tmp_path) is True


def test_csproj_glob_detects_dotnet(tmp_path: Path) -> None:
    (tmp_path / "Service.csproj").write_text("<Project/>\n")
    assert detect_runtime(tmp_path) == "dotnet"


def test_empty_dir_has_no_runtime(tmp_path: Path) -> None:
    assert detect_runtime(tmp_path) is None
    assert has_known_runtime(tmp_path) is False


def test_only_root_is_inspected(tmp_path: Path) -> None:
    """A marker nested in a subdir does not select a runtime — the root is the app."""
    nested = tmp_path / "service"
    nested.mkdir()
    (nested / "package.json").write_text("{}\n")
    assert detect_runtime(tmp_path) is None


def test_detection_is_deterministic_for_polyglot(tmp_path: Path) -> None:
    """Most-specific-first order: node (package.json) wins over python here."""
    (tmp_path / "package.json").write_text("{}\n")
    (tmp_path / "requirements.txt").write_text("flask\n")
    assert detect_runtime(tmp_path) == "node"


def test_marker_directory_does_not_count(tmp_path: Path) -> None:
    """A marker that is a directory, not a file, is not a usable manifest."""
    (tmp_path / "package.json").mkdir()
    assert detect_runtime(tmp_path) is None
