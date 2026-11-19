#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Install the review and visualization skills without replacing existing skills."""

import argparse
import os
import shutil
import sys
from pathlib import Path

SKILL_NAMES = ("visual-review", "create-pr-visualizations")
SOURCE_ROOT = Path(__file__).resolve().parents[1] / ".agents" / "skills"


def destination_root(target: str, dest: Path | None = None) -> Path:
    """Resolve the requested per-user skills directory."""
    if dest is not None:
        return dest.expanduser()
    if target == "claude":
        return Path.home() / ".claude" / "skills"
    if target == "codex":
        codex_home = os.environ.get("CODEX_HOME")
        return (
            Path(codex_home).expanduser() if codex_home else Path.home() / ".codex"
        ) / "skills"
    raise ValueError(f"Unknown installation target: {target}")


def install_skills(dest: Path, source_root: Path = SOURCE_ROOT) -> list[Path]:
    """Copy both skills, refusing existing destinations and rolling back failed copies."""
    resolved_dest = dest.resolve()
    for name in SKILL_NAMES:
        source = source_root / name
        resolved_source = source.resolve()
        if resolved_dest == resolved_source or resolved_source in resolved_dest.parents:
            raise ValueError(f"Destination must be outside the source skills: {dest}")
        if not (source / "SKILL.md").is_file():
            raise FileNotFoundError(f"Missing source skill: {source / 'SKILL.md'}")
        target = dest / name
        if target.exists() or target.is_symlink():
            raise FileExistsError(
                f"Skill already exists: {target}. Move it aside before installing."
            )
    dest.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for name in SKILL_NAMES:
            target = dest / name
            target.mkdir()
            created.append(target)
        for name in SKILL_NAMES:
            shutil.copytree(
                source_root / name,
                dest / name,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns(
                    "__pycache__", "*.pyc", "*.pyo", ".pytest_cache", ".ruff_cache"
                ),
            )
    except (OSError, shutil.Error):
        for target in reversed(created):
            shutil.rmtree(target)
        raise
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("codex", "claude"), default="codex")
    parser.add_argument(
        "--dest", type=Path, help="Explicit skills directory; overrides --target"
    )
    args = parser.parse_args(argv)
    try:
        installed = install_skills(destination_root(args.target, args.dest))
    except (OSError, shutil.Error, ValueError) as exc:
        print(f"install-skills: {exc}", file=sys.stderr)
        return 1
    for path in installed:
        print(f"Installed {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
