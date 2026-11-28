"""End to end with two seeds (SPEC 21.7, RUBRIC TEST-05): the real stack, every gate, scene 9.

The harness runs in this process; the seven services run as their own programs on free ports,
under a scratch prefix of this test session (`optest_...`, SPEC_DECISIONS 76). The first seed's
`small` data set is replayed and scored with enforcement; the second seed runs the whole demo, whose
scorecard is taken before scene 9 breaks the stack on purpose. Afterwards no database, role or
process of the test is left.
"""

from __future__ import annotations

import io
import json
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest

from eval_testkit.children import run_eval
from eval_testkit.env_files import set_values
from onepledge_evaluation.interface.cli import main
from onepledge_evaluation.interface.output import Console
from onepledge_evaluation.runtime.env_file import load
from onepledge_evaluation.runtime.local_stack import port_free
from onepledge_evaluation.runtime.postgres import PostgresServer
from onepledge_evaluation.runtime.stack_config import StackConfig
from onepledge_evaluation.settings import running_environment
from onepledge_testtools.scratch_databases import admin_url, new_name

pytestmark = pytest.mark.e2e

REPOSITORY = Path(__file__).resolve().parents[2]
SEEDS = (515_151, 626_262)
PROFILE = "small"
OFFSETS = (101, 102, 103, 200, 301, 302, 400)


@dataclass(frozen=True)
class Stack:
    """The working directory and the variables of the test's stack."""

    root: Path
    environ: dict[str, str]

    def run(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(list(argv), Console(out, err), root=self.root, environ=self.environ)
        return code, out.getvalue(), err.getvalue()

    def report(self, name: str) -> dict[str, object]:
        document = json.loads((self.root / "var" / "reports" / name).read_text(encoding="utf-8"))
        assert isinstance(document, dict)
        return document


def free_base() -> int:
    for base in range(42_000, 61_000, 1_000):
        if all(port_free(base + offset) for offset in OFFSETS):
            return base
    pytest.fail("no free port base between 42000 and 61000")


@pytest.fixture(scope="module")
def stack(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Stack]:
    root = tmp_path_factory.mktemp("stack")
    shutil.copy(REPOSITORY / ".env.example", root / ".env.example")
    url = urlsplit(admin_url())
    built = Stack(root, running_environment())
    assert built.run("env", "init", "--quiet")[0] == 0
    set_values(
        root,
        {
            "PG_ADMIN_URL": admin_url(),
            "PG_HOST": url.hostname or "localhost",
            "PG_PORT": str(url.port or 5432),
            "ONEPLEDGE_DB_PREFIX": new_name("e"),
            "ONEPLEDGE_PORT_BASE": str(free_base()),
        },
    )
    try:
        yield built
    finally:
        assert built.run("stack", "down", "--quiet")[0] == 0
        config = StackConfig.from_values(load(root))
        PostgresServer(config.admin_url.reveal()).drop(config.databases())
        leftover(built, config)


def leftover(stack: Stack, config: StackConfig) -> None:
    """No database or role of the prefix is left, and no service process."""
    with psycopg.connect(config.admin_url.reveal(), autocommit=True) as connection:
        databases = connection.execute(
            "SELECT count(*) FROM pg_database WHERE starts_with(datname, %s)", (config.prefix,)
        ).fetchone()
        roles = connection.execute(
            "SELECT count(*) FROM pg_roles WHERE starts_with(rolname, %s)", (config.prefix,)
        ).fetchone()
    assert databases == (0,) and roles == (0,)
    assert not list((stack.root / "var" / "run").glob("*.pid"))
    assert all(port_free(config.port_base + offset) for offset in OFFSETS)


def assert_every_gate(card: dict[str, object]) -> None:
    gates = card["gates"]
    assert isinstance(gates, list) and len(gates) == 8
    assert [gate["name"] for gate in gates if not gate["passed"]] == []
    for group in ("fraud", "honest_lookalikes"):
        results = card[group]
        assert isinstance(results, list) and results
        assert all(result["planted"] > 0 and result["missed"] == 0 for result in results)
    assert card["rows_outcome_other"] == 0
    assert card["false_alarms"] == {"total": 0, "by_group": {}}
    assert card["false_holds"] == {"total": 0, "by_group": {}}


def test_the_first_seed_replays_and_passes_every_gate_with_no_reader_on_stdout(stack: Stack) -> None:
    """`onepledge-eval scorecard ... | head -0`: the whole run still happens (SPEC_DECISIONS 159)."""
    arguments = ["scorecard", "--seed", str(SEEDS[0]), "--profile", PROFILE]
    run = run_eval(stack.root, arguments, stack.environ, closed_reader=True)
    assert run.code == 0, run.err
    assert "Unexpected error" not in run.err
    card = stack.report("scorecard.json")
    data_set = card["data_set"]
    assert isinstance(data_set, dict)
    assert (data_set["profile"], data_set["seed"], data_set["tapes"], data_set["banks"]) == (
        PROFILE,
        SEEDS[0],
        15,
        3,
    )
    assert_every_gate(card)
    assert not list((stack.root / "var" / "run").glob("*.pid")), "the scorecard left the stack running"


def test_the_second_seed_runs_every_scene_scene_9_included_and_passes_every_gate(stack: Stack) -> None:
    """The demo with nobody reading stdout runs every scene and the scorecard (SPEC_DECISIONS 159)."""
    arguments = ["demo", "--seed", str(SEEDS[1]), "--profile", PROFILE]
    run = run_eval(stack.root, arguments, stack.environ, closed_reader=True)
    assert run.code == 0, run.err
    assert "Unexpected error" not in run.err
    demo = stack.report("demo_report.json")
    scenes = demo["scenes"]
    assert isinstance(scenes, list)
    assert [(scene["scene"], scene["result"]) for scene in scenes] == [
        (number, "PASS") for number in (1, 2, 3, 4, 5, 7, 8, 9)
    ]
    history = scenes[-1]["facts"]
    assert history["audit_seq"] == history["audit_first_bad_seq"] is not None
    assert history["raw_submission"] is not None
    card = demo["scorecard"]
    assert isinstance(card, dict) and card["data_set"]["seed"] == SEEDS[1]
    assert_every_gate(card)
    narrative = (stack.root / "var" / "reports" / "demo_report.md").read_text(encoding="utf-8")
    assert narrative.isascii() and "Result: PASS" in narrative
    first = stack.root / "var" / "data" / f"{PROFILE}-{SEEDS[0]}" / "tapes" / "HARBOR"
    second = stack.root / "var" / "data" / f"{PROFILE}-{SEEDS[1]}" / "tapes" / "HARBOR"
    tapes = sorted(path.name for path in first.glob("S01_*.csv"))
    assert tapes and (first / tapes[0]).read_bytes() != (second / tapes[0]).read_bytes()
