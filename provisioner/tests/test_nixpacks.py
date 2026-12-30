"""M3 gate: Nixpacks emit — synthesize a Dockerfile from source, fail closed.

Unit, no Docker and no real `nixpacks` binary: `shutil.which` and `subprocess.run`
are monkeypatched, so this runs in the fast suite. The emit contract is a `.nixpacks/
Dockerfile` on success and a `BuildFailed` (with a `.log_tail`) on every failure.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from autosploit_provisioner.build import nixpacks
from autosploit_provisioner.build.nixpacks import NIXPACKS_DOCKERFILE, emit_dockerfile
from autosploit_provisioner.contracts.errors import BuildFailed


class _Completed:
    def __init__(self, returncode: int, stdout: str = "", stderr: str = "") -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _have_nixpacks(monkeypatch: pytest.MonkeyPatch, present: bool = True) -> None:
    monkeypatch.setattr(nixpacks.shutil, "which", lambda _name: "/usr/bin/nixpacks" if present else None)


def test_missing_binary_raises_buildfailed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _have_nixpacks(monkeypatch, present=False)

    with pytest.raises(BuildFailed) as exc:
        emit_dockerfile(tmp_path)

    assert "nixpacks binary not found" in str(exc.value)
    assert exc.value.log_tail == ""


def test_success_writes_and_returns_dockerfile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _have_nixpacks(monkeypatch)

    def fake_run(argv, **_kw):
        # emit mode: argv is `nixpacks build <ctx> --out <ctx>`; write the artifact.
        assert argv[:2] == ["nixpacks", "build"]
        assert "--out" in argv
        out = Path(argv[argv.index("--out") + 1]) / NIXPACKS_DOCKERFILE
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("FROM ghcr.io/railwayapp/nixpacks:latest\n")
        return _Completed(0, stdout="build plan ...")

    monkeypatch.setattr(nixpacks.subprocess, "run", fake_run)

    dockerfile = emit_dockerfile(tmp_path)

    assert dockerfile == tmp_path / NIXPACKS_DOCKERFILE
    assert dockerfile.is_file()


def test_nonzero_exit_raises_with_tail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _have_nixpacks(monkeypatch)
    monkeypatch.setattr(
        nixpacks.subprocess, "run", lambda *_a, **_k: _Completed(1, stderr="no start command could be found\n")
    )

    with pytest.raises(BuildFailed) as exc:
        emit_dockerfile(tmp_path)

    assert "exit 1" in str(exc.value)
    assert "no start command could be found" in exc.value.log_tail


def test_no_dockerfile_produced_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exit 0 but no artifact on disk still fails closed — never "nothing to build"."""
    _have_nixpacks(monkeypatch)
    monkeypatch.setattr(nixpacks.subprocess, "run", lambda *_a, **_k: _Completed(0, stdout="noop"))

    with pytest.raises(BuildFailed) as exc:
        emit_dockerfile(tmp_path)

    assert "produced no Dockerfile" in str(exc.value)


def test_timeout_raises_buildfailed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _have_nixpacks(monkeypatch)

    def fake_run(*_a, **_k):
        raise subprocess.TimeoutExpired(cmd="nixpacks", timeout=120, stderr="…")

    monkeypatch.setattr(nixpacks.subprocess, "run", fake_run)

    with pytest.raises(BuildFailed) as exc:
        emit_dockerfile(tmp_path)

    assert "timed out" in str(exc.value)
