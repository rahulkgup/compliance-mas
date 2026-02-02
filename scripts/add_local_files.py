#!/usr/bin/env python3
from __future__ import annotations

import argparse
import fnmatch
import os
import shutil
import sys
from pathlib import Path
from typing import Iterable

DEFAULT_EXCLUDES = [
    ".git",
    ".git/**",
    ".hg",
    ".hg/**",
    ".svn",
    ".svn/**",
    "__pycache__",
    "__pycache__/**",
    "node_modules",
    "node_modules/**",
    ".DS_Store",
]


def split_patterns(values: Iterable[str]) -> list[str]:
    patterns: list[str] = []
    for value in values:
        for item in value.split(","):
            item = item.strip()
            if item:
                patterns.append(item)
    return patterns


def matches_any(value: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(value, pattern) for pattern in patterns)


def should_exclude(
    rel_path: Path, exclude_patterns: list[str], is_dir: bool = False
) -> bool:
    if not exclude_patterns:
        return False
    posix_path = rel_path.as_posix()
    if matches_any(posix_path, exclude_patterns):
        return True
    if matches_any(rel_path.name, exclude_patterns):
        return True
    if is_dir:
        return matches_any(f"{posix_path}/", exclude_patterns)
    return False


def should_include(rel_path: Path, include_patterns: list[str]) -> bool:
    if not include_patterns:
        return True
    posix_path = rel_path.as_posix()
    return matches_any(posix_path, include_patterns) or matches_any(
        rel_path.name, include_patterns
    )


def iter_files(
    root: Path,
    include_patterns: list[str],
    exclude_patterns: list[str],
    follow_symlinks: bool,
) -> Iterable[tuple[Path, Path]]:
    if root.is_file():
        rel_path = Path(root.name)
        if should_include(rel_path, include_patterns):
            yield root, rel_path
        return

    if not root.is_dir():
        raise FileNotFoundError(f"Path does not exist: {root}")

    for dirpath, dirnames, filenames in os.walk(
        root, followlinks=follow_symlinks
    ):
        dir_path = Path(dirpath)
        rel_dir = dir_path.relative_to(root)
        dirnames[:] = [
            dirname
            for dirname in dirnames
            if not should_exclude(
                rel_dir / dirname, exclude_patterns, is_dir=True
            )
        ]

        for filename in filenames:
            rel_path = rel_dir / filename
            if should_exclude(rel_path, exclude_patterns):
                continue
            if not should_include(rel_path, include_patterns):
                continue
            yield dir_path / filename, rel_path


def plan_copies(
    sources: list[Path],
    dest_dir: Path,
    include_patterns: list[str],
    exclude_patterns: list[str],
    follow_symlinks: bool,
    overwrite: bool,
) -> list[tuple[Path, Path]]:
    planned: list[tuple[Path, Path]] = []
    seen_destinations: set[Path] = set()

    for source in sources:
        base_dir = dest_dir if source.is_file() else dest_dir / source.name
        for src_path, rel_path in iter_files(
            source, include_patterns, exclude_patterns, follow_symlinks
        ):
            dest_path = base_dir / rel_path
            if dest_path in seen_destinations:
                raise ValueError(
                    "Multiple inputs map to the same destination: "
                    f"{dest_path}"
                )
            if dest_path.exists() and not overwrite:
                raise FileExistsError(
                    f"Destination already exists: {dest_path}"
                )
            seen_destinations.add(dest_path)
            planned.append((src_path, dest_path))

    return planned


def copy_files(
    planned: list[tuple[Path, Path]], dry_run: bool
) -> list[Path]:
    copied: list[Path] = []
    for src_path, dest_path in planned:
        if dry_run:
            print(f"Would copy {src_path} -> {dest_path}")
            copied.append(dest_path)
            continue
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dest_path)
        print(f"Copied {src_path} -> {dest_path}")
        copied.append(dest_path)
    return copied


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Copy local files into the repository, preserving structure."
        )
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Files or directories to copy into the repo.",
    )
    parser.add_argument(
        "--dest",
        default="data/local",
        help="Destination directory inside the repo (default: data/local).",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=[],
        help="Include patterns (glob). Repeat or comma-separate values.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Exclude patterns (glob). Repeat or comma-separate values.",
    )
    parser.add_argument(
        "--follow-symlinks",
        action="store_true",
        help="Follow symlinks when walking directories.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite files that already exist in the destination.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned copies without writing files.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    sources = [Path(path).expanduser() for path in args.paths]
    dest_dir = Path(args.dest)
    include_patterns = split_patterns(args.include)
    exclude_patterns = DEFAULT_EXCLUDES + split_patterns(args.exclude)

    try:
        planned = plan_copies(
            sources,
            dest_dir,
            include_patterns,
            exclude_patterns,
            args.follow_symlinks,
            args.overwrite,
        )
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if not planned:
        print("No files matched the provided filters.", file=sys.stderr)
        return 1

    copy_files(planned, args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
