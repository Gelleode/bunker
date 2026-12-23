"""Pre-tasks applied to developer tasks."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from fabric import task

from .pty_patch import patch_invoke_pty

if TYPE_CHECKING:
    from invoke import Collection, Context


@task
def configure_logging(c: Context) -> None:  # noqa: ARG001
    """Configure root logging for task output."""
    logging.basicConfig(
        format="%(message)s",
        level=logging.INFO,
    )


@task
def configure_pty(c: Context) -> None:  # noqa: ARG001
    """Make local PTY runs follow the terminal size."""
    patch_invoke_pty()


def configure_pre_tasks(collection: Collection, *pre_tasks: Any) -> None:  # noqa: ANN401
    """Attach pre-tasks to every task in a collection and its subcollections."""
    for task_name in collection.task_names:
        task = collection[task_name]
        task.pre[:] = [*pre_tasks, *task.pre]
