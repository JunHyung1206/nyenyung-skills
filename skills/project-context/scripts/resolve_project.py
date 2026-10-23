#!/usr/bin/env python3
"""Resolve an external context directory without creating or changing any files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def git_value(directory, *args):
    result = subprocess.run(
        ["git", "-C", str(directory), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise ValueError("Cannot resolve a Git checkout at the supplied directory.")
    return result.stdout.strip()


def require_external(path):
    """Check resolved paths, including existing symlinks, against any Git worktree."""
    existing = path
    while not existing.exists():
        if existing.parent == existing:
            raise ValueError("Cannot locate an existing parent for the context directory.")
        existing = existing.parent
    if not existing.is_dir():
        raise ValueError("The context directory or its parent is a file.")
    result = subprocess.run(
        ["git", "-C", str(existing), "rev-parse", "--absolute-git-dir"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        raise ValueError("Context records must be outside every Git repository.")


def resolve_project(cwd, context_root=None):
    checkout = Path(git_value(Path(cwd).resolve(), "rev-parse", "--show-toplevel")).resolve()
    common = Path(git_value(checkout, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    codex_dir = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    context = Path(context_root).expanduser() if context_root is not None else codex_dir / "project-context"
    context = context.resolve()
    label_source = common.parent.name if common.name == ".git" else common.name
    label = re.sub(r"[^a-zA-Z0-9_-]+", "-", label_source).strip("-_").lower() or "project"
    identity = hashlib.sha256(os.fsencode(common)).hexdigest()[:12]
    project_id = f"{label[:48]}-{identity}"
    memory = (context / "projects" / project_id).resolve()

    for destination in (context, memory):
        if destination.is_relative_to(checkout) or destination.is_relative_to(common):
            raise ValueError("Context records must not be written inside the checkout or Git metadata.")
        require_external(destination)

    return {
        "project_id": project_id,
        "repo_root": str(checkout),
        "git_common_dir": str(common),
        "context_root": str(context),
        "memory_dir": str(memory),
        "index_file": str(memory / "INDEX.md"),
        "project_file": str(memory / "PROJECT.md"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", default=".", help="A directory inside the current project checkout")
    parser.add_argument("--context-root", help="An explicitly selected external context directory")
    args = parser.parse_args()
    try:
        result = resolve_project(args.cwd, args.context_root)
    except (ValueError, OSError) as error:
        print(f"project-context: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
