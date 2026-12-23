"""Fabric task entry point for development workflows."""

from invoke import Collection

from dev_tasks import lint, test
from dev_tasks.common import execute_task, program
from dev_tasks.pre_tasks import configure_logging, configure_pre_tasks, configure_pty

namespace = Collection(test, lint)

namespace.configure(
    {
        "namespace": namespace,
        "execute_task": execute_task,
        "program": program,
    }
)

configure_pre_tasks(namespace, configure_logging, configure_pty)
