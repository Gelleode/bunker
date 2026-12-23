"""Lint-related Fabric tasks."""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from fabric import task
from invoke import Collection

from .common import repo_path, uv
from .project_groups import discover_test_files, resolve_target_groups

if TYPE_CHECKING:
    from invoke import Context


def _run(c: Context, *args: str) -> None:
    with c.cd(repo_path(c)):
        c.run(f"{uv(c)} run --locked {shlex.join(args)}")


def _ruff_check(c: Context, paths: list[str], *, fix: bool, strict: bool = False) -> None:
    command = ["ruff", "check"]
    if strict:
        command.extend(["--config", "lint.per-file-ignores = {}"])
    if fix:
        command.append("--fix")
    _run(c, *command, *paths)


def _ruff_format(c: Context, paths: list[str], *, fix: bool) -> None:
    command = ["ruff", "format"]
    if not fix:
        command.append("--check")
    _run(c, *command, *paths)


@task(
    help={
        "target": "Space-separated files/folders or groups (android, ios, scripts, web).",
        "fix": "Apply Ruff fixes and formatting instead of checking only.",
    }
)
def ruff(c: Context, target: str = "", fix: bool = False) -> None:
    """Run Ruff checks (and formatting checks) on the repository or selected targets."""
    root = Path(repo_path(c))
    files_by_directory = discover_test_files(root)
    if target:
        paths = [path for group in resolve_target_groups(target, files_by_directory) for path in group]
        _ruff_check(c, paths, fix=fix)
        _ruff_format(c, paths, fix=fix)
        return

    all_test_files = [path for files in files_by_directory.values() for path in files]
    strict = ["android/app/src/main/python/pod_static.py"]
    if (root / "android/app/src/main/python/bunker_http").is_dir():
        strict.append("android/app/src/main/python/bunker_http")

    _ruff_check(c, ["android/app/src/main/python"], fix=fix)
    _ruff_check(c, all_test_files, fix=fix)
    _ruff_format(c, all_test_files, fix=fix)
    # Clear pyproject's legacy/test per-file ignores so the strict Ruff profile
    # applies to the owned production modules.
    _ruff_check(c, strict, fix=fix, strict=True)
    _ruff_format(c, strict, fix=fix)


@task(
    help={
        "target": "Space-separated files/folders or groups (android, ios, scripts, web).",
        "tool": "Type checker command; defaults to $MYPY or mypy.",
        "python": "Python executable for mypy; defaults to $MYPY_PYTHON.",
    }
)
def typecheck(c: Context, target: str = "", tool: str = "", python: str = "") -> None:
    """Run mypy (or another mypy-compatible checker) on the repository or selected targets."""
    root = Path(repo_path(c))
    checker = tool or os.environ.get("MYPY", "mypy")
    mypy_python = python or os.environ.get("MYPY_PYTHON", "")
    options = ["--config-file", "pyproject.toml"]
    if mypy_python:
        options.extend(["--python-executable", mypy_python])

    files_by_directory = discover_test_files(root)
    if target:
        for group in resolve_target_groups(target, files_by_directory):
            _run(c, checker, *options, *group)
        return

    _run(c, checker, *options)
    # Test directories share conftest.py basenames; check each directory
    # separately so mypy does not treat them as the same module.
    for files in files_by_directory.values():
        _run(c, checker, *options, *files)

    strict = ["android/app/src/main/python/pod_static.py"]
    if (root / "android/app/src/main/python/bunker_http").is_dir():
        strict.append("android/app/src/main/python/bunker_http")
    _run(c, checker, *options, *strict)


@task(pre=[ruff, typecheck])
def check(c: Context) -> None:
    """Run Ruff and type checks across the repository."""


namespace = Collection()
namespace.add_task(check, default=True)
namespace.add_task(ruff)
namespace.add_task(typecheck)
