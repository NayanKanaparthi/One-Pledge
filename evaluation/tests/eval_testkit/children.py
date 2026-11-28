"""`onepledge-eval` in a child process, with standard output read or closed before it writes."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from onepledge_testtools import processes

ENTRY = (
    "import os, sys\n"
    "os.chdir(sys.argv[1])\n"
    "from onepledge_evaluation.interface.cli import main\n"
    "sys.exit(main(sys.argv[2:]))\n"
)
TIMEOUT_SECONDS = 900


@dataclass(frozen=True)
class ChildRun:
    """What one run of the command left: its exit code and the text a reader could see."""

    code: int
    out: str
    err: str


def run_eval(root: Path, arguments: Sequence[str], env: Mapping[str, str], closed_reader: bool) -> ChildRun:
    """Run `onepledge-eval ARGUMENTS` in `root`, as under `| head -0` when `closed_reader`."""
    child = processes.start([processes.PYTHON, "-c", ENTRY, str(root), *arguments], env)
    assert child.stdout is not None and child.stderr is not None
    if closed_reader:
        child.stdout.close()
        err = child.stderr.read()
        child.stderr.close()
        return ChildRun(child.wait(timeout=TIMEOUT_SECONDS), "", err)
    out, err = child.communicate(timeout=TIMEOUT_SECONDS)
    return ChildRun(child.returncode, out, err)
