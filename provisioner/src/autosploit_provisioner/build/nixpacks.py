"""nixpacks — synthesize a Dockerfile from bare source (buildpack branch, M3).

The buildpack branch has no hand-written Dockerfile; `detect.detect_runtime` has
already confirmed a known language. This module shells out to the `nixpacks` binary
in **emit mode** (`nixpacks build <ctx> --out <ctx>`), which writes a Dockerfile and
its supporting assets under `<ctx>/.nixpacks/` **without building anything**. The
caller then feeds that Dockerfile to the build engine it already has:

  * Phase A (`build.booter`)   → `docker build` against the context.
  * Phase B (conductor)        → the existing Kaniko Pod (`--dockerfile=.nixpacks/
    Dockerfile`); the synthesized `FROM` base is mirrored like any external base,
    so the M7 default-deny egress and the SEAM split are untouched — the whole
    point of emit-not-build is that nothing here needs a Docker daemon or egress.

Emit is deterministic and offline (Nixpacks needs no network to *write* the
Dockerfile — only the later build pulls the base), so it is safe to run inside the
provisioner / conductor process. A missing binary or a non-zero exit is surfaced as
`BuildFailed` with a log tail, matching the booter's §8 contract.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..contracts.errors import BuildFailed

# Where `nixpacks build --out <dir>` drops the generated context, relative to <dir>.
NIXPACKS_SUBDIR = ".nixpacks"
NIXPACKS_DOCKERFILE = f"{NIXPACKS_SUBDIR}/Dockerfile"

# Trailing stderr lines attached to a BuildFailed, mirroring the booter's log tail.
_LOG_TAIL_LINES = 40
# Emit writes a Dockerfile; it does not build or pull, so it is fast. Guard against a
# hung binary rather than block an engagement forever.
_EMIT_TIMEOUT_S = 120.0


def emit_dockerfile(context: Path, *, timeout_s: float = _EMIT_TIMEOUT_S) -> Path:
    """Write a synthesized Dockerfile for `context` and return its path.

    Runs `nixpacks build <context> --out <context>`, producing
    `<context>/.nixpacks/Dockerfile`. Raises `BuildFailed` (with a `.log_tail`, §8)
    if the `nixpacks` binary is absent, the command fails or times out, or no
    Dockerfile is produced — the buildpack branch fails closed exactly like a broken
    Dockerfile build, never silently falling back to "nothing to build".
    """
    if shutil.which("nixpacks") is None:
        raise _failed(
            "nixpacks binary not found on PATH; the buildpack branch needs it to "
            "synthesize a Dockerfile from source (install nixpacks or supply a "
            "Dockerfile)",
            tail="",
        )

    try:
        # Fixed argv, no shell: context is a Path, never shell-interpolated.
        proc = subprocess.run(
            ["nixpacks", "build", str(context), "--out", str(context)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise _failed(
            f"nixpacks emit timed out after {timeout_s:g}s", tail=_tail_of(exc.stderr)
        ) from exc
    except OSError as exc:  # binary vanished between which() and run(), perms, …
        raise _failed(f"could not run nixpacks: {exc}", tail="") from exc

    if proc.returncode != 0:
        raise _failed(
            f"nixpacks emit failed (exit {proc.returncode})",
            tail=_tail_of(proc.stderr) or _tail_of(proc.stdout),
        )

    dockerfile = context / NIXPACKS_DOCKERFILE
    if not dockerfile.is_file():
        raise _failed(
            "nixpacks emit produced no Dockerfile; the source may not match any "
            "supported runtime",
            tail=_tail_of(proc.stderr) or _tail_of(proc.stdout),
        )
    return dockerfile


def _failed(message: str, *, tail: str) -> BuildFailed:
    """Build a `BuildFailed` carrying a log tail, like the booter's `_build_failed`."""
    err = BuildFailed(f"{message}\n{tail}" if tail else message)
    err.log_tail = tail
    return err


def _tail_of(text: str | None) -> str:
    """Last `_LOG_TAIL_LINES` non-empty lines of `text` (stderr/stdout)."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    return "\n".join(lines[-_LOG_TAIL_LINES:])
