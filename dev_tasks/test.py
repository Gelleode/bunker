"""Test-related Fabric tasks."""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from fabric import task
from invoke import Collection

from .common import repo_path, uv
from .project_groups import discover_test_files, resolve_target_directories

if TYPE_CHECKING:
    from invoke import Context


@task(
    help={
        "workers": "pytest-xdist workers ('auto', a number, or '0' to disable).",
        "target": "Space-separated paths or groups (android, ios, scripts, web).",
        "pytest_args": "Extra arguments forwarded to pytest.",
    }
)
def run(c: Context, workers: str = "auto", target: str = "", pytest_args: str = "") -> None:
    """Run the pytest suite discovered from the repository."""
    root = Path(repo_path(c))
    command = [uv(c), "run", "--locked", "python", "-m", "pytest", "-q"]
    if workers != "0":
        command.extend(["-n", workers, "--dist", "loadfile"])
    command.extend(shlex.split(pytest_args))
    if target:
        command.extend(resolve_target_directories(target, discover_test_files(root)))
    with c.cd(root):
        c.run(shlex.join(command))


namespace = Collection()
namespace.add_task(run, default=True)
