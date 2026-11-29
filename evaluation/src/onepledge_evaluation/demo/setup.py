"""Assembling one demo run: the context, the scenes in order, and scene 9's editor (SPEC 20.5)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.demo.context import BankIdentity, DemoContext
from onepledge_evaluation.demo.scene import Scene
from onepledge_evaluation.demo.scene_history import SceneNineEditHistory
from onepledge_evaluation.demo.scenes_detection import (
    SceneFiveInventedLoan,
    SceneFourDisguisedCopy,
    SceneThreeSecondBank,
)
from onepledge_evaluation.demo.scenes_onboarding import SceneOneBackBook, SceneTwoHonestPledge
from onepledge_evaluation.demo.scenes_release import SceneEightSameInstant, SceneSevenRelease
from onepledge_evaluation.demo.tamper import HistoryEditor
from onepledge_evaluation.replay.double_controls import DoubleControlClient
from onepledge_evaluation.replay.driver import ReplayDriver
from onepledge_evaluation.replay.sessions import Sessions
from onepledge_evaluation.scorecard.answer_key import AnswerKey

LOCKED = "LOCKED"


def build_context(
    data: DataSet,
    sessions: Sessions,
    doubles: Mapping[str, DoubleControlClient],
    banks: Mapping[str, BankIdentity],
    today: Callable[[], date],
) -> DemoContext:
    """The shared state of the scenes; replay progress lines are left out of the narrative."""
    driver = ReplayDriver(data, sessions, lambda _line: None)
    return DemoContext(
        data, data.manifest(), AnswerKey.load(data.directory), sessions, driver, doubles, banks, today
    )


def scenes() -> list[Scene]:
    """Scenes 1, 2, 3, 4, 5, 7 and 8, in the order they run."""
    return [
        SceneOneBackBook(),
        SceneTwoHonestPledge(),
        SceneThreeSecondBank(),
        SceneFourDisguisedCopy(),
        SceneFiveInventedLoan(),
        SceneSevenRelease(),
        SceneEightSameInstant(),
    ]


def history_scene(context: DemoContext, editor: HistoryEditor, bank: str) -> Scene:
    """Scene 9 against `bank`, releasing a loan of that bank's honest pledge (scene 2) at the end."""

    def locked_loan() -> tuple[str, str] | None:
        pledges = [
            s.step_id
            for s in context.manifest.steps
            if s.scene == SceneTwoHonestPledge.number and s.bank_code == bank and s.step_id in context.records
        ]
        for step_id in pledges:
            step = context.manifest.step(step_id)
            facilities = context.client(bank).facilities(context.officer(bank))
            facility = next(
                (str(f["facility_id"]) for f in facilities if f.get("code") == step.facility_code), None
            )
            loan = next(
                (row.loan_id for row in context.items(step_id) if row.outcome == LOCKED and row.loan_id), None
            )
            if facility is not None and loan is not None:
                return facility, loan
        return None

    return SceneNineEditHistory(editor, bank, locked_loan)
