"""Running the console programs of layer 1 as child processes (SPEC 2.1, 20.2).

The harness never imports a service: it starts `onepledge-bank`, `onepledge-outside`,
`onepledge-datagen` and the doubles by their console script name, with an argument list (never a
shell) and an environment it builds itself. This module holds the one `subprocess` call of the
package. A program that fails is reported by the sentence it printed for a human on stderr; its JSON
log lines are not repeated.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import IO

from onepledge_evaluation.errors import CommandFailedError

DEFAULT_TIMEOUT_SECONDS = 600.0
_CONTINUATION = "  "


@dataclass(frozen=True)
class ProgramResult:
    """The exit code and the two streams of one finished program."""

    program: str
    code: int
    stdout: str
    stderr: str

    def sentence(self) -> str:
        """The human sentence the program printed on stderr, wrapped lines joined; JSON lines skipped."""
        joined: list[str] = []
        for line in self.stderr.splitlines():
            if not line.strip() or line.lstrip().startswith("{"):
                continue
            if line.startswith(_CONTINUATION) and joined:
                joined[-1] += " " + line.strip()
            else:
                joined.append(line.strip())
        return joined[-1] if joined else f"{self.program} exited with status {self.code}."


def locate(program: str, environment: Mapping[str, str]) -> str:
    """The absolute path of an installed console program, or a CommandFailedError saying to install it."""
    found = shutil.which(program, path=environment.get("PATH"))
    if found is None:
        raise CommandFailedError(f"{program} is not installed; run make setup first.")
    return found


def start(
    program: str,
    arguments: Sequence[str],
    environment: Mapping[str, str],
    output: IO[bytes] | None = None,
    detach: bool = False,
) -> subprocess.Popen[bytes]:
    """Start a program; with `output` both streams go to it, with `detach` in its own session."""
    command = [locate(program, environment), *arguments]
    return subprocess.Popen(  # noqa: S603 - an argument list of an installed layer 1 program, never a shell
        command,
        env=dict(environment),
        stdin=subprocess.DEVNULL,
        stdout=output if output is not None else subprocess.PIPE,
        stderr=subprocess.STDOUT if output is not None else subprocess.PIPE,
        start_new_session=detach,
    )


def run(
    program: str,
    arguments: Sequence[str],
    environment: Mapping[str, str],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> ProgramResult:
    """Run a program to its end and return what it printed; it is killed after `timeout` seconds."""
    process = start(program, arguments, environment)
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        step = " ".join([program, *arguments[:1]])
        raise CommandFailedError(f"{step} did not finish within {timeout:.0f} seconds.") from None
    return ProgramResult(
        program,
        process.returncode,
        out.decode("utf-8", errors="replace"),
        err.decode("utf-8", errors="replace"),
    )


def checked(result: ProgramResult, step: str) -> ProgramResult:
    """`result` when it succeeded; otherwise a CommandFailedError with the step and the program's sentence."""
    if result.code != 0:
        raise CommandFailedError(f"{step} failed: {result.sentence()}")
    return result
