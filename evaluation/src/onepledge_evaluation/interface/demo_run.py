"""`onepledge-eval demo`: fresh databases to the narrative and the scorecard (SPEC 20.5).

The setup prints its one line per step; then the narrative header, each scene block as its scene
ends, the summary, the scorecard, the report paths and the total duration. The same content goes
to `var/reports/demo_report.md` and `demo_report.json`. Exit 1 when a scene or a gate fails.
"""

from __future__ import annotations

import time
from datetime import UTC, date, datetime

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.demo.context import BankIdentity
from onepledge_evaluation.demo.narrative import (
    Narrative,
    SceneBlock,
    header_text,
    render_json,
    render_markdown,
    scene_text,
    summary_text,
)
from onepledge_evaluation.demo.runner import DemoResult, DemoRunner
from onepledge_evaluation.demo.setup import build_context, history_scene, scenes
from onepledge_evaluation.demo.tamper import HistoryEditor
from onepledge_evaluation.interface.output import Console
from onepledge_evaluation.interface.runs import FreshRun
from onepledge_evaluation.interface.scoring import (
    SCORECARD_JSON,
    SCORECARD_MD,
    doubles,
    observe,
    write_reports,
)
from onepledge_evaluation.runtime.topology import BANKS
from onepledge_evaluation.scorecard.model import Scorecard
from onepledge_evaluation.scorecard.render_text import render_text

DEMO_MD = "demo_report.md"
DEMO_JSON = "demo_report.json"
REPORT_NAMES = (SCORECARD_MD, SCORECARD_JSON)
STOPPED_NOTE = "The stack is stopped (--keep-running keeps it)."
HISTORY_BANK = BANKS[0]


def _today() -> date:
    return datetime.now(UTC).date()


class DemoCommand:
    """One run of `onepledge-eval demo`."""

    def __init__(self, run: FreshRun, console: Console) -> None:
        self._keep_running = False
        self._run = run
        self._harness = run.harness
        self._console = console

    def _print(self, lines: list[str]) -> None:
        for line in lines:
            self._console.line(line)

    def execute(self, seed: int, profile: str, keep_running: bool) -> int:
        """Fresh start, scenes, scorecard, reports; the stack is stopped unless `keep_running`."""
        started, started_at = time.monotonic(), datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._keep_running = keep_running
        try:
            data = self._run.start(seed, profile)
            return self._narrate(data, seed, profile, started, started_at)
        finally:
            if not keep_running:
                self._harness.stack.down(quiet=True)

    def _banks(self, data: DataSet) -> dict[str, BankIdentity]:
        names = data.reference().bank_names
        config = self._harness.config
        return {
            bank.code: BankIdentity(
                bank.code, names.get(bank.code, bank.name), config.bank_secret(bank, "MEMBER_ID")
            )
            for bank in BANKS
        }

    def _scenes(self, data: DataSet, header: dict[str, str], services: list[tuple[str, int]]) -> DemoResult:
        harness = self._harness
        sessions = self._run.sessions(data)
        context = build_context(data, sessions, doubles(harness), self._banks(data), _today)
        self._print(header_text(Narrative(header, services, (), None, (), 0.0)))
        database = harness.config.bank_database(HISTORY_BANK)
        editor = HistoryEditor(harness.config.app_url(database), harness.config.superuser_url(database))

        def score() -> Scorecard:
            card = observe(harness, data, sessions, announce=False).scorecard
            write_reports(harness, card)
            return card

        history = history_scene(context, editor, HISTORY_BANK.code)
        return DemoRunner(context, scenes(), history, score, self._show).run()

    def _show(self, block: SceneBlock) -> None:
        self._print(scene_text(block))

    def _narrate(self, data: DataSet, seed: int, profile: str, started: float, started_at: str) -> int:
        harness = self._harness
        services = [(service.name, service.port) for service in harness.catalog.definitions()]
        header = {
            "Data set": f"profile {profile}, seed {seed}, {harness.paths.relative(data.directory)}",
            "Started": started_at,
        }
        result = self._scenes(data, header, services)
        reports = harness.paths.reports_dir
        paths = [harness.paths.relative(reports / name) for name in (DEMO_MD, DEMO_JSON, *REPORT_NAMES)]
        if not self._keep_running:
            harness.stack.down(quiet=True)
        note = "The stack is still running." if self._keep_running else STOPPED_NOTE
        narrative = Narrative(
            header, services, result.scenes, result.scorecard, paths, time.monotonic() - started, note
        )
        (reports / DEMO_MD).write_text(render_markdown(narrative), encoding="utf-8")
        (reports / DEMO_JSON).write_text(render_json(narrative), encoding="utf-8")
        self._print(summary_text(narrative))
        self._print(render_text(result.scorecard).splitlines())
        verdict = "PASS" if narrative.passed else "FAIL"
        self._print(
            [
                "Reports: " + ", ".join(paths),
                f"Total duration: {narrative.duration_seconds:.1f} seconds",
                f"Demo result: {verdict}",
            ]
        )
        return self._exit(narrative)

    def _exit(self, narrative: Narrative) -> int:
        if narrative.passed:
            return 0
        failed = [str(scene.number) for scene in narrative.scenes if not scene.passed]
        scorecard = narrative.scorecard
        gates = [gate.name for gate in scorecard.gates if not gate.passed] if scorecard else []
        self._console.error(
            f"The demo failed: scenes {', '.join(failed) or 'none'}; gates {', '.join(gates) or 'none'}."
        )
        return 1
