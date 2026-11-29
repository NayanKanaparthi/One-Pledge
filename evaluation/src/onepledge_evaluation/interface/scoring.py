"""Scoring a replayed data set and writing the three scorecard renderings (SPEC 20.4)."""

from __future__ import annotations

from pathlib import Path

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.interface.composition import Harness
from onepledge_evaluation.interface.output import Console, Json
from onepledge_evaluation.replay.double_controls import DoubleControlClient
from onepledge_evaluation.replay.sessions import Sessions
from onepledge_evaluation.runtime.topology import BANKS, KEY_HOLDER_1, KEY_HOLDER_2, REGISTRY
from onepledge_evaluation.scorecard.model import Scorecard
from onepledge_evaluation.scorecard.render_documents import render_json, render_markdown, scorecard_document
from onepledge_evaluation.scorecard.render_text import render_text
from onepledge_evaluation.scorecard.runner import ScorecardRun, ScoredRun

SCORECARD_MD = "scorecard.md"
SCORECARD_JSON = "scorecard.json"


def doubles(harness: Harness) -> dict[str, DoubleControlClient]:
    """The test controls of the registry and both key holder doubles, by service name."""
    config = harness.config
    key = config.secret("FAKE_TEST_CONTROL_KEY")
    ports = {
        REGISTRY: config.registry_port(),
        KEY_HOLDER_1: config.key_holder_port(KEY_HOLDER_1),
        KEY_HOLDER_2: config.key_holder_port(KEY_HOLDER_2),
    }
    return {
        name: DoubleControlClient(name, config.url_of(port), key, harness.bulk_http)
        for name, port in ports.items()
    }


def identities(harness: Harness, data: DataSet) -> dict[str, list[str]]:
    """Each bank's code, name and member id: what an alert at another bank must never contain."""
    names = data.reference().bank_names
    return {
        bank.code: [bank.code, names.get(bank.code, bank.name), harness.config.bank_secret(bank, "MEMBER_ID")]
        for bank in BANKS
    }


def observe(harness: Harness, data: DataSet, sessions: Sessions, announce: bool = True) -> ScoredRun:
    """Observe the replayed data set and build its scorecard."""
    if announce:
        harness.report("score: observing every row through the bank APIs and scanning for raw values")
    run = ScorecardRun(
        data, sessions, list(doubles(harness).values()), harness.paths.log_dir, identities(harness, data)
    )
    return run.run()


def write_reports(harness: Harness, card: Scorecard) -> tuple[Path, Path]:
    """Write `var/reports/scorecard.md` and `scorecard.json`; return their paths."""
    reports = harness.paths.reports_dir
    reports.mkdir(parents=True, exist_ok=True)
    markdown, document = reports / SCORECARD_MD, reports / SCORECARD_JSON
    markdown.write_text(render_markdown(card), encoding="utf-8")
    document.write_text(render_json(card), encoding="utf-8")
    return markdown, document


def print_scorecard(harness: Harness, card: Scorecard, console: Console, paths: tuple[Path, Path]) -> None:
    """The console scorecard and where the two report files are."""
    for line in render_text(card).splitlines():
        console.line(line)
    console.line()
    console.line(f"Reports: {harness.paths.relative(paths[0])}, {harness.paths.relative(paths[1])}")


def finish(card: Scorecard, console: Console, enforce: bool) -> int:
    """Exit 0 when every gate passed or gates are not enforced; otherwise name the failed gates."""
    if card.passed or not enforce:
        return 0
    failed = [gate.name for gate in card.gates if not gate.passed]
    console.error(f"Scorecard: {len(failed)} of {len(card.gates)} gates failed: {', '.join(failed)}.")
    return 1


def score_data_set(
    harness: Harness, data: DataSet, sessions: Sessions, console: Console, enforce: bool
) -> int:
    """Observe, write and print the scorecard of a replayed data set."""
    card = observe(harness, data, sessions).scorecard
    paths = write_reports(harness, card)
    print_scorecard(harness, card, console, paths)
    document: dict[str, Json] = {
        "scorecard": scorecard_document(card),
        "reports": [harness.paths.relative(path) for path in paths],
    }
    console.result(document)
    return finish(card, console, enforce)
