"""build — resolve a workdir into a BuildPlan, then build + run it (docs/provisioner.md §4 rows 2-3).

Slices with a one-way dependency (§4): `detect` names the language runtime of a
workdir (pure); `resolver` turns a workdir into a frozen `BuildPlan` (pure, no
Docker), picking the dockerfile or buildpack branch; `nixpacks` synthesizes a
Dockerfile for the buildpack branch; `booter` consumes the plan to build the image
and run a labeled container (first Docker touch, M3). `ENGAGEMENT_LABEL` is
re-exported here because teardown (M5) keys off the very same label the booter
stamps on.
"""

from __future__ import annotations

from .booter import ENGAGEMENT_LABEL, boot, run_image
from .detect import detect_runtime, has_known_runtime
from .nixpacks import NIXPACKS_DOCKERFILE, emit_dockerfile
from .resolver import resolve_build

__all__ = [
    "ENGAGEMENT_LABEL",
    "NIXPACKS_DOCKERFILE",
    "boot",
    "detect_runtime",
    "emit_dockerfile",
    "has_known_runtime",
    "resolve_build",
    "run_image",
]
