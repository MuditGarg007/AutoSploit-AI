"""M1 gate (docs/provisioner.md §11 M1): resolver ladder + exact reject paths.

Pure, tmp_path only, zero Docker. Every §8 reject string asserted verbatim —
those strings are the contract with the CLI/conductor, so they are pinned here.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from autosploit_provisioner.build.resolver import resolve_build
from autosploit_provisioner.contracts.errors import ProvisionError, UnsupportedBuild
from autosploit_provisioner.contracts.plan import BuildPlan


def test_dockerfile_only_yields_plan(tmp_path: Path) -> None:
    df = tmp_path / "Dockerfile"
    df.write_text("FROM scratch\n")

    plan = resolve_build(tmp_path)

    assert isinstance(plan, BuildPlan)
    assert plan.branch == "dockerfile"
    assert plan.context == tmp_path
    assert plan.dockerfile == df


def test_compose_only_rejects_with_deferred_message(tmp_path: Path) -> None:
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")

    with pytest.raises(UnsupportedBuild) as exc:
        resolve_build(tmp_path)

    assert str(exc.value) == "compose deferred, Dockerfile only for MVP"


@pytest.mark.parametrize("name", ["docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"])
def test_all_compose_filenames_rejected(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("services: {}\n")

    with pytest.raises(UnsupportedBuild) as exc:
        resolve_build(tmp_path)

    assert str(exc.value) == "compose deferred, Dockerfile only for MVP"


def test_empty_dir_rejects_with_no_buildable_message(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedBuild) as exc:
        resolve_build(tmp_path)

    assert str(exc.value) == "no Dockerfile or recognized runtime; nothing to build"


@pytest.mark.parametrize(
    ("marker", "runtime"),
    [
        ("package.json", "node"),
        ("requirements.txt", "python"),
        ("pyproject.toml", "python"),
        ("go.mod", "go"),
        ("Cargo.toml", "rust"),
        ("Gemfile", "ruby"),
        ("pom.xml", "java"),
    ],
)
def test_known_runtime_yields_buildpack_plan(tmp_path: Path, marker: str, runtime: str) -> None:
    (tmp_path / marker).write_text("{}\n")

    plan = resolve_build(tmp_path)

    assert plan.branch == "buildpack"
    assert plan.context == tmp_path
    assert plan.dockerfile is None  # synthesized at build time, not on disk yet
    assert plan.runtime == runtime


def test_csproj_glob_yields_dotnet_buildpack(tmp_path: Path) -> None:
    (tmp_path / "App.csproj").write_text("<Project/>\n")

    plan = resolve_build(tmp_path)

    assert plan.branch == "buildpack"
    assert plan.runtime == "dotnet"


def test_dockerfile_beats_detected_runtime(tmp_path: Path) -> None:
    """A hand-written Dockerfile wins over runtime detection (documented precedence)."""
    df = tmp_path / "Dockerfile"
    df.write_text("FROM scratch\n")
    (tmp_path / "package.json").write_text("{}\n")

    plan = resolve_build(tmp_path)

    assert plan.branch == "dockerfile"
    assert plan.dockerfile == df


def test_runtime_beats_compose(tmp_path: Path) -> None:
    """A detected runtime builds (buildpack) rather than hitting the compose reject."""
    (tmp_path / "go.mod").write_text("module x\n")
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")

    plan = resolve_build(tmp_path)

    assert plan.branch == "buildpack"
    assert plan.runtime == "go"


def test_dockerfile_wins_when_both_present(tmp_path: Path) -> None:
    """Documented precedence: Dockerfile beats compose when both sit in the dir."""
    df = tmp_path / "Dockerfile"
    df.write_text("FROM scratch\n")
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")

    plan = resolve_build(tmp_path)

    assert plan.branch == "dockerfile"
    assert plan.dockerfile == df


def test_dockerfile_directory_is_not_usable(tmp_path: Path) -> None:
    """A `Dockerfile` that is a directory is not a file — falls through to reject."""
    (tmp_path / "Dockerfile").mkdir()

    with pytest.raises(UnsupportedBuild) as exc:
        resolve_build(tmp_path)

    assert str(exc.value) == "no Dockerfile or recognized runtime; nothing to build"


def test_unsupported_build_is_provision_error() -> None:
    """One exception root so the CLI/conductor catch cleanly (§8)."""
    assert issubclass(UnsupportedBuild, ProvisionError)
