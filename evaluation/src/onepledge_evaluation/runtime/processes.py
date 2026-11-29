"""The pid files of the stack and the processes they name (SPEC 20.2).

A pid file `var/run/<service>.pid` holds the pid of the service's own program, so `kill -9 $(cat
var/run/bank-harbor.pid)` stops exactly that process. A pid is the service's only while that process
is alive and, where the system shows command lines (`/proc`), runs the service's program; a pid
file that names anything else is stale and is removed, never signalled. Children this process
started are reaped through their handles, so an exited one is never mistaken for a running one;
`stop` also waits, up to five seconds, until a stopped process another parent must reap has left
the process table, so nothing of the stack is listed afterwards, not even as a zombie.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path

from onepledge_evaluation.runtime.paths import WorkPaths
from onepledge_evaluation.text_values import IntegerIssue, parse_integer_text

MAX_PID = 2**31 - 1
REAP_WAIT_SECONDS = 5.0
_PROC = Path("/proc")


class ProcessTable:
    """Reads, writes and checks the pid files of one stack."""

    def __init__(self, paths: WorkPaths) -> None:
        self._paths = paths
        self._children: dict[int, subprocess.Popen[bytes]] = {}

    def adopt(self, service: str, child: subprocess.Popen[bytes]) -> None:
        """Record a child this process started and write its pid file."""
        self._children[child.pid] = child
        self._paths.run_dir.mkdir(parents=True, exist_ok=True)
        self._paths.pid_file(service).write_text(f"{child.pid}\n", encoding="ascii")

    def pid(self, service: str) -> int | None:
        """The pid in the service's pid file, or None when there is none or it is not a pid."""
        try:
            text = self._paths.pid_file(service).read_text(encoding="ascii").strip()
        except (FileNotFoundError, UnicodeDecodeError):
            return None
        value = parse_integer_text(text, 1, MAX_PID)
        return None if isinstance(value, IntegerIssue) else value

    def forget(self, service: str) -> None:
        """Remove the service's pid file."""
        self._paths.pid_file(service).unlink(missing_ok=True)

    def alive(self, pid: int, program: str) -> bool:
        """Whether `pid` is a live process running `program`."""
        child = self._children.get(pid)
        if child is not None:
            return child.poll() is None
        try:
            os.kill(pid, 0)
        except (ProcessLookupError, PermissionError):
            return False
        command = _command_line(pid)
        return command is None or program in command

    def running(self, service: str, program: str) -> int | None:
        """The pid of the service when its process is alive; a stale pid file is removed."""
        pid = self.pid(service)
        if pid is None:
            return None
        if self.alive(pid, program):
            return pid
        self.forget(service)
        return None

    def stop(self, pid: int, program: str, grace: float) -> None:
        """SIGTERM, up to `grace` seconds for the process to exit, then SIGKILL."""
        self._signal(pid, signal.SIGTERM)
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            if not self.alive(pid, program):
                break
            time.sleep(0.1)
        else:
            self._signal(pid, signal.SIGKILL)
            self._wait_gone(pid, program)
        child = self._children.pop(pid, None)
        if child is not None:
            child.wait()
        self._wait_reaped(pid)

    @staticmethod
    def _wait_reaped(pid: int) -> None:
        deadline = time.monotonic() + REAP_WAIT_SECONDS
        while _is_zombie(pid) and time.monotonic() < deadline:
            time.sleep(0.1)

    def _wait_gone(self, pid: int, program: str) -> None:
        for _ in range(50):
            if not self.alive(pid, program):
                return
            time.sleep(0.1)

    @staticmethod
    def _signal(pid: int, number: signal.Signals) -> None:
        try:
            os.kill(pid, number)
        except ProcessLookupError:
            return


def _command_line(pid: int) -> str | None:
    """The command line of `pid` where the system shows it (`/proc`), else None."""
    path = _PROC / str(pid) / "cmdline"
    try:
        return path.read_bytes().replace(b"\0", b" ").decode("utf-8", errors="replace")
    except OSError:
        return None


def _is_zombie(pid: int) -> bool:
    """Whether `pid` has exited and still waits in the process table for its parent (`/proc`)."""
    try:
        stat = (_PROC / str(pid) / "stat").read_text(encoding="ascii", errors="replace")
    except OSError:
        return False
    return stat.rsplit(")", 1)[-1].split()[:1] == ["Z"]
