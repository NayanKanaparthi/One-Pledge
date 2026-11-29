"""Scenes 7 and 8 of the demo: a release lets another bank take a loan; a race gives one lock (SPEC 20.5)."""

from __future__ import annotations

from collections import Counter

from onepledge_evaluation.demo.context import DemoContext
from onepledge_evaluation.demo.narrative import short
from onepledge_evaluation.demo.scene import Findings, Scene
from onepledge_evaluation.scorecard.observation import ObservedRow

LOCKED, CONFLICT, RELEASED = "LOCKED", "CONFLICT", "RELEASED"


class SceneSevenRelease(Scene):
    """Scene 7: a bank releases loans and another bank can then take them with no alert."""

    number = 7
    title = "A release lets another bank take the loan"

    def __init__(self) -> None:
        self._alerts_before: dict[str, int] = {}

    def prepare(self, context: DemoContext, findings: Findings) -> None:
        """Count every bank's alerts before the release."""
        self._alerts_before = {bank: len(context.alerts(bank)) for bank in context.banks}

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Released loans, the same cars locked again with no alert, and no new alert anywhere."""
        steps = self.steps(context)
        rows: dict[tuple[str, int], ObservedRow] = {}
        for step in steps:
            rows.update({(step, row.row_number): row for row in context.items(step)})
        released = [r for r in rows.values() if r.outcome == RELEASED]
        moved = [
            (row.ref.step_id, row.ref.row_number)
            for case in context.cases()
            if any(r.expected.outcome == RELEASED for r in case.rows)
            for row in case.rows
            if row.ref.step_id in steps and row.expected.outcome == LOCKED
        ]
        taken = [rows.get(key) for key in moved]
        locked_quietly = [
            row for row in taken if row is not None and row.outcome == LOCKED and not row.alerts
        ]
        after = {bank: len(context.alerts(bank)) for bank in context.banks}
        new_alerts = sum(after[bank] - self._alerts_before.get(bank, 0) for bank in after)
        by_bank = Counter(row.bank_code for row in locked_quietly)
        releaser = released[0].bank_code if released else ""
        findings.say(
            f"{context.banks[releaser].name if releaser else 'No bank'} released {len(released):,} loans "
            f"in step {steps[0]}."
        )
        findings.say(
            f"The same cars, moved or refinanced, were pledged again: {len(locked_quietly):,} of "
            f"{len(moved):,} rows were locked with no alert ("
            + ", ".join(f"{count:,} at {context.banks[bank].name}" for bank, count in sorted(by_bank.items()))
            + ")."
        )
        findings.say(f"No bank received a new alert in this scene ({new_alerts:,} new alerts).")
        findings.expect(bool(released), "nothing was released")
        findings.expect(
            len(locked_quietly) == len(moved) and bool(moved),
            "a moved or refinanced row is not locked quietly",
        )
        findings.expect(new_alerts == 0, f"{new_alerts} new alerts")
        findings.facts.update(
            {
                "released": len(released),
                "relocked": len(locked_quietly),
                "expected": len(moved),
                "new_alerts": new_alerts,
            }
        )
        for step in steps:
            findings.show(
                f"{step} tape {short(context.records[step].submission_id)}: GET /v1/tapes/{{id}}/items"
            )


class SceneEightSameInstant(Scene):
    """Scene 8: two banks submit the same loan at the same instant and exactly one gets it."""

    number = 8
    title = "Two banks submit at the same instant"

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """For each raced loan exactly one bank holds the lock and the other has a conflict."""
        steps = self.steps(context)
        rows: dict[tuple[str, int], ObservedRow] = {}
        for step in steps:
            rows.update({(step, row.row_number): row for row in context.items(step)})
        races = [case for case in context.cases() if case.race_group is not None]
        winners: Counter[str] = Counter()
        exact_pairs = 0
        for case in races:
            pair = [rows.get((row.ref.step_id, row.ref.row_number)) for row in case.rows]
            outcomes = sorted(row.outcome for row in pair if row is not None)
            if outcomes == [CONFLICT, LOCKED]:
                exact_pairs += 1
                winners.update(row.bank_code for row in pair if row is not None and row.outcome == LOCKED)
        banks = " and ".join(context.banks[context.manifest.step(step).bank_code].name for step in steps)
        findings.say(
            f"{banks} uploaded steps {' and '.join(steps)} at the same instant, with {len(races):,} loans "
            "on both tapes."
        )
        findings.say(
            f"For {exact_pairs:,} of the {len(races):,} raced loans exactly one bank holds the lock and the "
            "other has a conflict; the registry decides each one in a single transaction."
        )
        findings.say(
            "Wins per bank: "
            + (", ".join(f"{context.banks[b].name} {n:,}" for b, n in sorted(winners.items())) or "none")
            + "."
        )
        findings.expect(bool(races) and exact_pairs == len(races), "a race did not give exactly one lock")
        findings.facts.update(
            {"races": len(races), "one_lock_one_conflict": exact_pairs, "wins": dict(winners.items())}
        )
        for step in steps:
            findings.show(
                f"{step} tape {short(context.records[step].submission_id)}: GET /v1/tapes/{{id}}/items"
            )
