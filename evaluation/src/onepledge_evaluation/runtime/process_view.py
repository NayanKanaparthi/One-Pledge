"""What the operating system shows about a process: its state and its command line (SPEC 20.2).

Linux shows both under `/proc`. macOS and the BSDs have no `/proc`, so there the same two facts come
from `ps`. `for_this_system()` picks the source once. Both sources answer the same questions the
same way, and the tests run every source the machine has, so the stack stops the same on a laptop
as on a Linux server.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Protocol

PS_TIMEOUT_SECONDS = 5.0
ZOMBIE = "Z"


class ProcessView(Protocol):
    """Reads one process's state letter and command line, or None when the process is not listed."""

    def state(self, pid: int) -> str | None:
        """The one letter state of `pid` (`Z` for an exited process its parent has not reaped)."""
        ...

    def command_line(self, pid: int) -> str | None:
        """The command line of `pid`, its arguments joined by spaces."""
        ...


class ProcFileView:
    """Reads `/proc/<pid>/stat` and `/proc/<pid>/cmdline` (Linux)."""

    def __init__(self, root: Path = Path("/proc")) -> None:
        self._root = root

    def available(self) -> bool:
        """Whether this system has a process file system to read."""
        return (self._root / "self" / "stat").exists()

    def state(self, pid: int) -> str | None:
        """The state letter: the first field after the parenthesised command name."""
        try:
            stat = (self._root / str(pid) / "stat").read_text(encoding="ascii", errors="replace")
        except OSError:
            return None
        fields = stat.rsplit(")", 1)[-1].split()
        return fields[0] if fields else None

    def command_line(self, pid: int) -> str | None:
        """The NUL separated arguments of `cmdline`, joined by spaces."""
        try:
            raw = (self._root / str(pid) / "cmdline").read_bytes()
        except OSError:
            return None
        return raw.replace(b"\0", b" ").decode("utf-8", errors="replace").strip()


class PsView:
    """Asks `ps` (macOS, the BSDs, and Linux too); `-ww` keeps long command lines whole."""

    def __init__(self, program: str) -> None:
        self._program = program

    def state(self, pid: int) -> str | None:
        """The first letter of `ps -o stat=`, which adds flags such as `+` after the state."""
        answer = self._ask(pid, "stat")
        return answer[:1] if answer else None

    def command_line(self, pid: int) -> str | None:
        """The `ps -o command=` column."""
        return self._ask(pid, "command")

    def _ask(self, pid: int, column: str) -> str | None:
        arguments = [self._program, "-ww", "-o", f"{column}=", "-p", str(pid)]
        try:
            done = subprocess.run(  # noqa: S603 - the system ps with fixed arguments and a pid, no shell
                arguments, capture_output=True, check=False, timeout=PS_TIMEOUT_SECONDS
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        answer = done.stdout.decode("utf-8", errors="replace").strip()
        return answer if done.returncode == 0 and answer else None


class UnseenView:
    """For a system with neither `/proc` nor `ps`: nothing is known beyond what signals tell."""

    def state(self, pid: int) -> str | None:
        """Unknown."""
        del pid
        return None

    def command_line(self, pid: int) -> str | None:
        """Unknown."""
        del pid
        return None


def for_this_system() -> ProcessView:
    """`/proc` where the system has it, else `ps`, else nothing."""
    proc = ProcFileView()
    if proc.available():
        return proc
    program = shutil.which("ps")
    return PsView(program) if program else UnseenView()


def every_view_of_this_system() -> list[ProcessView]:
    """Every source this machine can read, so a test can hold them to the same answers."""
    views: list[ProcessView] = []
    proc = ProcFileView()
    if proc.available():
        views.append(proc)
    program = shutil.which("ps")
    if program:
        views.append(PsView(program))
    return views
