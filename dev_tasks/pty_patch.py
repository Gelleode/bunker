"""Patch Invoke's local PTY handling to follow the outer terminal."""

from __future__ import annotations

import contextlib
import os
import signal
import struct
import sys
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from invoke import terminals as invoke_terminals
from invoke.runners import Local
from invoke.terminals import pty_size

if TYPE_CHECKING:
    from types import FrameType

if os.name == "posix":
    import fcntl
    import termios
else:
    fcntl = None
    termios = None

_UNSET = object()

__all__ = ["patch_invoke_pty"]


def _terminal_size_for_fd(fd: int) -> tuple[int, int] | None:
    try:
        size = os.get_terminal_size(fd)
    except OSError:
        return None
    if size.columns > 0 and size.lines > 0:
        return (size.columns, size.lines)
    return None


def _detect_pty_size() -> tuple[int | None, int | None]:
    """Detect the terminal size even when standard streams are pipes."""
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            fd = stream.fileno()
        except (AttributeError, OSError, ValueError):
            continue
        size = _terminal_size_for_fd(fd)
        if size is not None:
            return size
    if os.name == "posix":
        with contextlib.suppress(OSError):
            with Path("/dev/tty").open("rb") as tty:
                size = _terminal_size_for_fd(tty.fileno())
            if size is not None:
                return size
    columns = os.environ.get("COLUMNS")
    lines = os.environ.get("LINES")
    if columns and lines:
        with contextlib.suppress(ValueError):
            width, height = int(columns), int(lines)
            if width > 0 and height > 0:
                return (width, height)
    return (None, None)


def _resize_local_pty(runner: Local) -> None:
    if fcntl is None or termios is None:
        return
    cols, rows = pty_size()
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    try:
        fcntl.ioctl(runner.parent_fd, termios.TIOCSWINSZ, winsize)
    except OSError:
        return
    try:
        pgrp = os.tcgetpgrp(runner.parent_fd)
    except OSError:
        pgrp = runner.pid
    try:
        os.killpg(pgrp, signal.SIGWINCH)
    except OSError:
        with contextlib.suppress(OSError):
            os.kill(runner.pid, signal.SIGWINCH)


def _patch_local_pty_resize() -> None:
    if getattr(Local, "_bunker_pty_resize_patched", False):
        return
    original_start = Local.start
    original_stop = Local.stop

    def start(self: Local, command: str, shell: str, env: dict[str, Any]) -> None:
        original_start(self, command, shell, env)
        if not self.using_pty:
            return
        if threading.current_thread() is not threading.main_thread():
            return

        def handle_winch(signum: int, frame: FrameType | None) -> None:  # noqa: ARG001
            _resize_local_pty(self)

        cast("Any", self)._bunker_previous_winch = signal.getsignal(signal.SIGWINCH)  # noqa: SLF001
        signal.signal(signal.SIGWINCH, handle_winch)

    def stop(self: Local) -> None:
        previous = getattr(self, "_bunker_previous_winch", _UNSET)
        if previous is not _UNSET:
            cast("Any", self)._bunker_previous_winch = _UNSET  # noqa: SLF001
            signal.signal(signal.SIGWINCH, cast("Any", previous))
        original_stop(self)

    Local.start = start
    Local.stop = stop
    cast("Any", Local)._bunker_pty_resize_patched = True  # noqa: SLF001


def patch_invoke_pty() -> None:
    """Make local PTY runs detect and follow the terminal size."""
    if os.name != "posix" or not hasattr(signal, "SIGWINCH"):
        return
    if not getattr(invoke_terminals, "_bunker_pty_size_patched", False):
        cast("Any", invoke_terminals)._pty_size = _detect_pty_size  # noqa: SLF001
        cast("Any", invoke_terminals)._bunker_pty_size_patched = True  # noqa: SLF001
    _patch_local_pty_resize()
