"""Shared helpers for Fabric tasks."""

from __future__ import annotations

from pathlib import Path

from fabric import task
from fabric.main import program
from invoke import Context, Executor

LOCAL_REPO_PATH = Path(__file__).resolve().parents[1]

__all__ = [
    "LOCAL_REPO_PATH",
    "configure_uv",
    "execute_task",
    "program",
    "repo_path",
    "uv",
]


def repo_path(c: Context) -> Path | str:
    """Repository path in the current execution environment."""
    return getattr(c.config, "repo_path", LOCAL_REPO_PATH)


def execute_task(context: Context, name: str, **kwargs: object) -> object:
    """Execute another task from the configured namespace."""
    namespace = context.config.namespace
    return Executor(namespace, config=context.config).execute((name, kwargs))


@task
def configure_uv(c: Context) -> None:
    """Ensure the locked uv environment is synced."""
    if c.config.get("_bunker_uv_synced", False):
        return
    with c.cd(repo_path(c)):
        c.run("uv sync --locked")
    c.config["_bunker_uv_synced"] = "1"


@task(pre=[configure_uv])
def uv(c: Context) -> str:
    """Sync the uv environment and return the uv command prefix."""
    # Direct Task calls do not execute pre-tasks, so invoke it explicitly too.
    configure_uv(c)
    return "uv"
