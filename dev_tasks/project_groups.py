"""Shared discovery and grouping of Python test targets."""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

IGNORED_DIRS = {
    "__pycache__",
    "build",
    "dist",
    "node_modules",
}

__all__ = [
    "IGNORED_DIRS",
    "discover_test_files",
    "resolve_target_directories",
    "resolve_target_groups",
]


def _is_test_file(name: str) -> bool:
    return name.endswith(".py") and (name == "conftest.py" or name.startswith("test_") or name.endswith(("_test.py", "_testlib.py")))


def discover_test_files(root: Path) -> dict[str, list[str]]:
    """Discover test files grouped by their relative directory."""
    files_by_directory: dict[str, list[str]] = {}
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames if name not in IGNORED_DIRS and not name.startswith("."))
        directory = Path(current)
        files = sorted((directory / name).relative_to(root).as_posix() for name in filenames if _is_test_file(name))
        if files:
            files_by_directory[directory.relative_to(root).as_posix()] = files
    return files_by_directory


def _aliases(files_by_directory: Mapping[str, list[str]]) -> set[str]:
    return {directory.split("/", 1)[0] for directory in files_by_directory} | set(files_by_directory)


def resolve_target_groups(target: str, files_by_directory: Mapping[str, list[str]]) -> list[list[str]]:
    """Resolve target tokens to test file groups (one group per directory or explicit list)."""
    aliases = _aliases(files_by_directory)
    groups: list[list[str]] = []
    explicit: list[str] = []
    for token in shlex.split(target):
        if token in aliases:
            for directory, files in files_by_directory.items():
                if directory == token or directory.startswith(f"{token}/"):
                    groups.append(files)
        else:
            explicit.append(token)
    if explicit:
        groups.append(explicit)
    return groups


def resolve_target_directories(target: str, files_by_directory: Mapping[str, list[str]]) -> list[str]:
    """Resolve target tokens to pytest paths (directories for group aliases)."""
    aliases = _aliases(files_by_directory)
    directories: list[str] = []
    for token in shlex.split(target):
        if token in aliases:
            directories.extend(directory for directory in files_by_directory if directory == token or directory.startswith(f"{token}/"))
        else:
            directories.append(token)
    return directories
