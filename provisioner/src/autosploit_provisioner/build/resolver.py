"""resolver — workdir → BuildPlan, with the §8 reject ladder (docs/provisioner.md §4 row 2, M1).

Pure and Docker-free so the fast test suite runs with no daemon. The ladder is
most-specific-first, Render-style, so a plain source repo builds with no
hand-written Dockerfile:

  1. `Dockerfile` is a real file            → `BuildPlan(branch="dockerfile", …)`.
  2. no Dockerfile, a known runtime detected → `BuildPlan(branch="buildpack", …)`
     (the Dockerfile is synthesized at build time by Nixpacks; see `detect`/`nixpacks`).
  3. no Dockerfile/runtime, a compose file   → `UnsupportedBuild("compose deferred, …")`.
  4. none of the above                       → `UnsupportedBuild("no Dockerfile or …")`.

Dockerfile wins over a detected runtime, which wins over compose (documented
precedence); a `Dockerfile` that is a *directory* is not a usable file and falls
through to the buildpack/compose tiers.
"""

from __future__ import annotations

from pathlib import Path

from ..contracts.errors import UnsupportedBuild
from ..contracts.plan import BuildPlan
from .detect import detect_runtime

# compose filenames Docker itself honors — any of these, without a Dockerfile, is the
# deferred compose branch (§9), not a hard "nothing to build".
_COMPOSE_FILENAMES = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")


def resolve_build(workdir: Path) -> BuildPlan:
    """Resolve `workdir` into a `BuildPlan`, or raise the matching §8 `UnsupportedBuild`.

    A root `Dockerfile` (a real file) yields the dockerfile plan and takes precedence.
    Otherwise a known language runtime yields the buildpack plan (Dockerfile
    synthesized at build time). Failing both, a compose file present means the
    deferred branch; an unrecognizable dir means nothing to build.
    """
    dockerfile = workdir / "Dockerfile"
    if dockerfile.is_file():
        return BuildPlan(branch="dockerfile", context=workdir, dockerfile=dockerfile)

    runtime = detect_runtime(workdir)
    if runtime is not None:
        return BuildPlan(branch="buildpack", context=workdir, dockerfile=None, runtime=runtime)

    if any((workdir / name).exists() for name in _COMPOSE_FILENAMES):
        raise UnsupportedBuild("compose deferred, Dockerfile only for MVP")

    raise UnsupportedBuild("no Dockerfile or recognized runtime; nothing to build")
