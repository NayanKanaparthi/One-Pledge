"""`onepledge-eval`: the layer 1 harness on the command line (SPEC 20.1).

Every command runs from the working directory that holds `.env` and `var/` (the repository root
under `make`). Each prints one progress line per step (SPEC 2.3), its result as aligned text or,
with `--json`, as one JSON document, and an expected failure as one sentence on stderr with exit 1;
a usage error exits 2 and an unexpected one prints the last resort sentence (SPEC 19).
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from onepledge_evaluation.errors import EvaluationError
from onepledge_evaluation.interface import run_commands, stack_commands
from onepledge_evaluation.interface.composition import Harness
from onepledge_evaluation.interface.output import (
    Console,
    ProductParser,
    common_options,
    parse_arguments,
    run_guarded,
)
from onepledge_evaluation.interface.reader_safe import flush_standard_output
from onepledge_evaluation.runtime.topology import SERVICE_ORDER
from onepledge_evaluation.settings import process_environment
from onepledge_evaluation.text_values import MAX_INTEGER, IntegerIssue, parse_integer_text

PROFILES = ("full", "small", "example")
_STEP_ID = re.compile(r"S[0-9]{2}")
type Handler = Callable[[argparse.Namespace, Harness, Console], int]


def seed_argument(text: str) -> int:
    """`--seed`: ASCII digits only, 0 to 999,999,999,999,999,999 (SPEC_DECISIONS 37)."""
    seed = parse_integer_text(text, 0, MAX_INTEGER)
    if isinstance(seed, IntegerIssue):
        raise argparse.ArgumentTypeError(
            "must be a whole number from 0 to 999,999,999,999,999,999 in ASCII digits"
        )
    return seed


def directory_argument(text: str) -> Path:
    """A directory argument: an empty value is a usage error, not the current directory."""
    if not text.strip():
        raise argparse.ArgumentTypeError("must name a directory, not be empty")
    return Path(text)


def step_argument(text: str) -> str:
    """`--until-step`: a step id such as S07."""
    if _STEP_ID.fullmatch(text) is None:
        raise argparse.ArgumentTypeError("must be a step id such as S07")
    return text


def _add(
    commands: argparse._SubParsersAction[ProductParser], name: str, summary: str, text: str
) -> ProductParser:
    parser: ProductParser = commands.add_parser(
        name, parents=[common_options()], help=summary, description=text
    )
    return parser


def _run_options(parser: ProductParser, enforce: bool) -> None:
    parser.add_argument("--seed", type=seed_argument, required=True, metavar="N", help="seed of the data set")
    parser.add_argument(
        "--profile", required=True, choices=PROFILES, help="size profile: full, small or example"
    )
    parser.add_argument(
        "--keep-running", action="store_true", help="leave the stack running at the end (for inspection)"
    )
    if enforce:
        parser.add_argument("--no-enforce", action="store_true", help="exit 0 even when a gate fails")


type Commands = argparse._SubParsersAction[ProductParser]
DATA_DIR_HELP = "the data set directory, for example var/data/small-1234"


def _group(commands: Commands, name: str, summary: str, destination: str) -> Commands:
    group = commands.add_parser(name, help=summary, description=summary.capitalize() + ".")
    return group.add_subparsers(dest=destination, required=True, metavar="ACTION")


def _env_commands(commands: Commands) -> None:
    actions = _group(commands, "env", "write the root .env file", "env_action")
    init = _add(
        actions,
        "init",
        "write .env from .env.example with fresh secrets",
        "Copy .env.example to .env, put a fresh secret in place of every CHANGE_ME and the values "
        "derived from them, and write it with mode 0600. An existing .env is left unchanged.",
    )
    init.add_argument("--force", action="store_true", help="replace an existing .env")


def _stack_commands(commands: Commands) -> None:
    actions = _group(commands, "stack", "start, stop or show the local stack", "stack_action")
    for name, summary in (
        ("up", "start every service that is not running"),
        ("down", "stop every service"),
        ("status", "one line per service: name, pid, port, up or down"),
    ):
        _add(actions, name, summary, summary.capitalize() + ".")
    stack_env = _add(
        actions,
        "env",
        "print the export lines of one service",
        "Print the shell export lines of one service's process environment, for eval in a "
        "developer shell. The lines hold that service's secrets, as its process does.",
    )
    stack_env.add_argument(
        "service", choices=SERVICE_ORDER, metavar="SERVICE", help="service: " + ", ".join(SERVICE_ORDER)
    )


def _db_commands(commands: Commands) -> None:
    actions = _group(commands, "db", "provision, migrate or reset the databases", "db_action")
    _add(actions, "up", "create the roles and databases (idempotent)", "Provision the four databases.")
    _add(
        actions, "migrate", "migrate the four databases to head", "Run every migration to head as the owner."
    )
    _add(
        actions,
        "reset",
        "drop the four databases and their roles, then up and migrate",
        "Drop only this prefix's four databases and eight roles, then provision and migrate them.",
    )


def _data_commands(commands: Commands) -> None:
    seed = _add(
        commands,
        "seed",
        "load a data set into the databases",
        "Load outside records, outside records clients, each bank's reference data and the demo users.",
    )
    seed.add_argument("--data-dir", type=directory_argument, required=True, metavar="DIR", help=DATA_DIR_HELP)
    replay = _add(
        commands,
        "replay",
        "replay a data set's timeline through the bank APIs",
        "Upload every tape of the manifest in order and wait for each to finish.",
    )
    replay.add_argument(
        "--data-dir", type=directory_argument, required=True, metavar="DIR", help=DATA_DIR_HELP
    )
    replay.add_argument("--until-step", type=step_argument, metavar="SXX", help="stop after this step")
    score = _add(
        commands,
        "score",
        "score a replayed data set against its answer key",
        "Observe every row through the bank APIs and grade it.",
    )
    score.add_argument(
        "--data-dir", type=directory_argument, required=True, metavar="DIR", help=DATA_DIR_HELP
    )
    score.add_argument("--no-enforce", action="store_true", help="exit 0 even when a gate fails")


def _run_commands(commands: Commands) -> None:
    scorecard = _add(
        commands,
        "scorecard",
        "fresh databases, replay every tape, print the scorecard",
        "From fresh databases: generate the data set, seed, start the stack, replay, score.",
    )
    _run_options(scorecard, enforce=True)
    demo = _add(
        commands,
        "demo",
        "the scenes of layer 1 from fresh databases, then the scorecard",
        "Scenes 1, 2, 3, 4, 5, 7, 8 and 9 with measured numbers, then the scorecard.",
    )
    _run_options(demo, enforce=False)


def build_parser() -> ProductParser:
    """The argument parser of every command of SPEC 20.1."""
    parser = ProductParser(
        prog="onepledge-eval", description="The OnePledge layer 1 harness: stack, replay, scorecard, demo."
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for add in (_env_commands, _stack_commands, _db_commands, _data_commands, _run_commands):
        add(commands)
    return parser


HANDLERS: dict[str, Handler] = {
    "env": stack_commands.env_init,
    "db": stack_commands.db,
    "seed": stack_commands.seed,
    "stack": stack_commands.stack,
    "replay": run_commands.replay,
    "score": run_commands.score,
    "scorecard": run_commands.scorecard,
    "demo": run_commands.demo,
}


def main(
    argv: Sequence[str] | None = None,
    console: Console | None = None,
    root: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    """Entry point. Exit 0 on success, 1 on failure, 2 on a usage error.

    `root` (default: the working directory) holds `.env` and `var/`; `environ` (default: this
    process's environment) is where the child processes' `PATH` and the other variables any
    program needs to run come from.
    """
    out = console or Console()
    try:
        arguments = parse_arguments(build_parser(), argv, out)
        out.json_mode, out.wide, out.quiet = arguments.json, arguments.wide, arguments.quiet
        variables = process_environment() if environ is None else dict(environ)
        harness = Harness(root or Path.cwd(), variables, out.progress)
        return run_guarded(lambda: _run(arguments, harness, out), out, debug=arguments.debug)
    finally:
        flush_standard_output()  # a reader that stopped early never changes the exit code


def _run(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    try:
        return HANDLERS[arguments.command](arguments, harness, console)
    except EvaluationError as error:
        console.failure(error.code, error.sentence)
        return 1
    finally:
        harness.close()
