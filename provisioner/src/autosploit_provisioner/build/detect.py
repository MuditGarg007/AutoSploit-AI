"""detect — Render-style language-runtime detection from a workdir (M1, buildpack tier).

Pure and Docker-free, like `resolver`: it only looks at which marker files exist in
the context root, so the fast test suite runs with no daemon and both the Phase A
booter and the Phase B conductor can reuse it (the conductor already imports the
provisioner, §4 one-way rule).

A match means "this source can be built without a hand-written Dockerfile" — the
actual Dockerfile is synthesized later by Nixpacks (`build.nixpacks`). The order is
most-specific-first so a polyglot repo resolves to one deterministic runtime; the
name returned is informational (recorded on the `BuildPlan` and the manifest), not a
Nixpacks provider id — Nixpacks re-detects for the real plan.
"""

from __future__ import annotations

from pathlib import Path

# (runtime name, marker filenames) — presence of any marker, at the context root,
# selects that runtime. Glob markers (e.g. C#'s `*.csproj`) are handled separately.
_RUNTIME_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("node", ("package.json",)),
    ("python", ("requirements.txt", "pyproject.toml", "Pipfile", "setup.py")),
    ("go", ("go.mod",)),
    ("rust", ("Cargo.toml",)),
    ("ruby", ("Gemfile",)),
    ("php", ("composer.json",)),
    ("java", ("pom.xml", "build.gradle", "build.gradle.kts")),
    ("elixir", ("mix.exs",)),
    ("deno", ("deno.json", "deno.jsonc")),
    ("dart", ("pubspec.yaml",)),
    ("swift", ("Package.swift",)),
    ("clojure", ("project.clj", "deps.edn")),
    ("zig", ("build.zig",)),
    ("crystal", ("shard.yml",)),
    ("haskell", ("stack.yaml",)),
)

# Runtimes selected by a glob rather than a fixed filename (project-named manifests).
_RUNTIME_GLOBS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("dotnet", ("*.csproj", "*.fsproj", "*.vbproj")),
    ("python", ("*.whl",)),
)


def detect_runtime(workdir: Path) -> str | None:
    """Name the language runtime buildable from `workdir`, or None if none is known.

    Only the context root is inspected (not nested subdirs): a buildpack build treats
    the root as the app, matching Render/Nixpacks. Returns the first match in
    most-specific-first order so the result is deterministic for a polyglot repo.
    """
    for runtime, markers in _RUNTIME_MARKERS:
        if any((workdir / name).is_file() for name in markers):
            return runtime
    for runtime, patterns in _RUNTIME_GLOBS:
        if any(any(workdir.glob(pattern)) for pattern in patterns):
            return runtime
    return None


def has_known_runtime(workdir: Path) -> bool:
    """True when `workdir` can be built by a buildpack (a runtime marker is present)."""
    return detect_runtime(workdir) is not None
