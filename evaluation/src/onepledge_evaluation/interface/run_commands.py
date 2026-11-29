"""`replay`, `score`, `scorecard` and `demo` (SPEC 20.1, 20.3 to 20.5)."""

from __future__ import annotations

import argparse
from pathlib import Path

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.interface.composition import Harness
from onepledge_evaluation.interface.demo_run import DemoCommand
from onepledge_evaluation.interface.output import Console, Json
from onepledge_evaluation.interface.runs import FreshRun, replay_records


def replay(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """Replay the timeline of a data set against the running stack."""
    directory: Path = arguments.data_dir
    run = FreshRun(harness)
    records = run.replay(DataSet(directory), arguments.until_step)
    console.line(f"replay: {len(records)} steps completed from {directory}")
    steps: list[Json] = replay_records(records)
    console.result({"data_dir": str(directory), "steps": steps})
    return 0


def score(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """Score a replayed data set against its answer key, on the running stack."""
    return FreshRun(harness).score(DataSet(arguments.data_dir), console, enforce=not arguments.no_enforce)


def scorecard(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """Fresh databases, replay every tape, print and write the scorecard."""
    run = FreshRun(harness)
    return run.scorecard(
        arguments.seed, arguments.profile, console, arguments.keep_running, not arguments.no_enforce
    )


def demo(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """The scenes from fresh databases, then the scorecard."""
    return DemoCommand(FreshRun(harness), console).execute(
        arguments.seed, arguments.profile, arguments.keep_running
    )
