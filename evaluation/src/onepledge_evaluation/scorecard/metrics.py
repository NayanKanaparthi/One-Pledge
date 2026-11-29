"""`ScorecardBuilder`: grades every observed row against the answer key (SPEC 20.4).

Every number is computed here from the observations and the key: planted, as expected and missed
per case type; false alarms (a row expected to have no alert and no conflict that has one) and false
holds (a row expected LOCKED that was REJECTED or HELD_LOCAL), each grouped by case type or BASELINE;
data quality per kind; blind spots, reported and never graded; rows whose outcome is OTHER (a row of
the timeline the bank did not report counts as one). The descriptions of expected outcomes are
derived from the key's own expectations, so nothing about a case type is written here.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

from onepledge_evaluation.dataset import Manifest
from onepledge_evaluation.scorecard.answer_key import (
    FIXED,
    LOCKED_OR_CONFLICT,
    REJECTED,
    AnswerKey,
    PlantedCase,
    RowExpectation,
)
from onepledge_evaluation.scorecard.gates import gates
from onepledge_evaluation.scorecard.matching import race_mismatches, row_mismatches
from onepledge_evaluation.scorecard.model import (
    BASELINE,
    BLIND_SPOT,
    FRAUD,
    HONEST,
    BlindSpotResult,
    CaseTypeResult,
    MissedCase,
    PrivacyResult,
    QualityResult,
    Scorecard,
)
from onepledge_evaluation.scorecard.observation import HELD_LOCAL, OTHER, Observations, ObservedRow

type RowKey = tuple[str, int]
LOCKED, CONFLICT, RELEASED = "LOCKED", "CONFLICT", "RELEASED"


def describe_expected(case: PlantedCase) -> str:
    """The expected outcome of a case in words, from its rows' expectations."""
    expectations = [row.expected for row in case.rows]
    outcomes = {expected.outcome for expected in expectations}
    if LOCKED_OR_CONFLICT in outcomes:
        return "one lock, one conflict"
    conflict = next((e for e in expectations if e.outcome == CONFLICT), None)
    if conflict is not None:
        basis = "" if conflict.match_kind == "EXACT" else f" ({(conflict.match_basis or '').lower()})"
        return f"registry {conflict.match_kind}{basis}"
    if REJECTED in outcomes:
        return "rejected in cleaning"
    if HELD_LOCAL in outcomes:
        return "held by local checks"
    if RELEASED in outcomes:
        return "released, locked, no alert"
    return "locked, no alert"


def describe_observed(row: ObservedRow | None) -> str:
    """An observed outcome in words, for the blind spot line."""
    if row is None:
        return "not reported"
    alerts = "no alert" if not row.alerts else f"{len(row.alerts)} alerts"
    return f"{row.outcome.lower().replace('_', ' ')} with {alerts}"


class ScorecardBuilder:
    """Builds the scorecard of one replayed data set."""

    def __init__(self, key: AnswerKey, manifest: Manifest, observations: Observations) -> None:
        self._key = key
        self._manifest = manifest
        self._observations = observations
        self._facility = {step.step_id: step.facility_code for step in manifest.steps}
        self._fixed: dict[RowKey, set[str]] = {}
        for row in key.messiness:
            if row.expected_action == FIXED:
                self._fixed.setdefault((row.ref.step_id, row.ref.row_number), set()).add(row.expected_problem)
        self._case_type: dict[RowKey, str] = {
            (row.ref.step_id, row.ref.row_number): case.case_type for case in key.cases for row in case.rows
        }

    def _universe(self) -> list[RowKey]:
        return [
            (step.step_id, number) for step in self._manifest.steps for number in range(1, step.data_rows + 1)
        ]

    def _inherent(self, step_id: str) -> frozenset[str]:
        return self._key.inherent_fixes.get(self._facility.get(step_id, ""), frozenset())

    def _row_failures(self, key: RowKey, expected: RowExpectation) -> list[str]:
        observed = self._observations.row(*key)
        return row_mismatches(expected, observed, frozenset(self._fixed.get(key, ())), self._inherent(key[0]))

    def _grade_case(self, case: PlantedCase) -> tuple[list[str], str | None]:
        if case.race_group is not None:
            rows = [self._observations.row(r.ref.step_id, r.ref.row_number) for r in case.rows]
            return race_mismatches(rows)
        reasons = []
        for row in case.rows:
            key = (row.ref.step_id, row.ref.row_number)
            failures = self._row_failures(key, row.expected)
            if failures:
                observed = self._observations.row(*key)
                seen = observed.summary() if observed is not None else "not reported"
                reasons.append(f"{key[0]} row {key[1]}: {', '.join(failures)} (observed {seen})")
        return reasons, None

    def _expectations(self) -> dict[RowKey, tuple[RowExpectation, str]]:
        """Every row's expectation and group; race rows are left out (they are graded as pairs)."""
        expected: dict[RowKey, tuple[RowExpectation, str]] = {}
        for key in self._universe():
            expected[key] = (self._key.baseline, BASELINE)
        for quality in self._key.messiness:
            if quality.expected_action == REJECTED:
                rejected = RowExpectation(
                    REJECTED,
                    frozenset({quality.expected_problem}),
                    REJECTED,
                    frozenset(),
                    {},
                    None,
                    None,
                    frozenset(),
                    frozenset(),
                    None,
                )
                expected[(quality.ref.step_id, quality.ref.row_number)] = (rejected, BASELINE)
        for case in self._key.cases:
            for row in case.rows:
                key = (row.ref.step_id, row.ref.row_number)
                if case.race_group is not None:
                    expected.pop(key, None)
                else:
                    expected[key] = (row.expected, case.case_type)
        return expected

    def build(self, privacy: PrivacyResult) -> Scorecard:
        """The scorecard, with the privacy counts measured by the scanners."""
        results, race_wins = self._case_results()
        alarms, holds = self._alarms_and_holds()
        quality, unexpected = self._quality()
        universe = self._universe()
        other = sum(1 for key in universe if self._outcome(key) == OTHER)
        honest = tuple(
            replace(r, false_alarms=alarms.get(r.case_type, 0)) for r in results if r.category == HONEST
        )
        planted_rows = set(self._case_type) | self._quality_rows()
        draft = Scorecard(
            profile=self._key.profile,
            seed=self._key.seed,
            tape_rows=len(universe),
            tapes=len(self._manifest.steps),
            banks=len({step.bank_code for step in self._manifest.steps}),
            fraud=tuple(r for r in results if r.category == FRAUD),
            honest=honest,
            blind_spots=self._blind_spots(),
            quality=quality,
            unexpected_fixes=unexpected,
            baseline_rows=sum(1 for key in universe if key not in planted_rows),
            false_alarms=alarms,
            false_holds=holds,
            other_rows=other,
            race_wins=race_wins,
            privacy=privacy,
            gates=(),
        )
        return replace(draft, gates=gates(draft))

    def _outcome(self, key: RowKey) -> str:
        row = self._observations.row(*key)
        return OTHER if row is None else row.outcome

    def _quality_rows(self) -> set[RowKey]:
        return {(row.ref.step_id, row.ref.row_number) for row in self._key.messiness}

    def _case_results(self) -> tuple[list[CaseTypeResult], dict[str, int]]:
        by_type: dict[str, list[PlantedCase]] = {}
        for case in self._key.cases:
            if case.category != BLIND_SPOT:
                by_type.setdefault(case.case_type, []).append(case)
        results, wins = [], Counter[str]()
        for case_type, cases in by_type.items():
            missed = []
            for case in cases:
                reasons, winner = self._grade_case(case)
                if reasons:
                    missed.append(MissedCase(case.case_id, "; ".join(reasons)))
                elif winner is not None:
                    wins[winner] += 1
            descriptions = sorted({describe_expected(case) for case in cases})
            results.append(
                CaseTypeResult(
                    case_type,
                    cases[0].category,
                    " / ".join(descriptions),
                    len(cases),
                    len(cases) - len(missed),
                    tuple(missed),
                    0,
                )
            )
        return results, dict(sorted(wins.items()))

    def _alarms_and_holds(self) -> tuple[dict[str, int], dict[str, int]]:
        alarms, holds = Counter[str](), Counter[str]()
        for key, (expected, group) in self._expectations().items():
            observed = self._observations.row(*key)
            if observed is None:
                continue
            if not expected.expects_alarm and (observed.alerts or observed.outcome == CONFLICT):
                alarms[group] += 1
            if expected.outcome == LOCKED and observed.outcome in {REJECTED, HELD_LOCAL}:
                holds[group] += 1
        return dict(sorted(alarms.items())), dict(sorted(holds.items()))

    def _quality(self) -> tuple[tuple[QualityResult, ...], int]:
        planted, handled = Counter[str](), Counter[str]()
        handling: dict[str, tuple[str, str]] = {}
        for row in self._key.messiness:
            planted[row.kind] += 1
            handling[row.kind] = (row.expected_action, row.expected_problem)
            observed = self._observations.row(row.ref.step_id, row.ref.row_number)
            if observed is None:
                continue
            accepted = observed.disposition != REJECTED
            if row.expected_action == FIXED and accepted and row.expected_problem in observed.problems(FIXED):
                handled[row.kind] += 1
            if (
                row.expected_action == REJECTED
                and not accepted
                and row.expected_problem in observed.problems(REJECTED)
            ):
                handled[row.kind] += 1
        unexpected = 0
        for key, (expected, _) in self._expectations().items():
            observed = self._observations.row(*key)
            if observed is None or expected.disposition == REJECTED:
                continue
            allowed = (
                expected.cleaning_problems | frozenset(self._fixed.get(key, ())) | self._inherent(key[0])
            )
            if not observed.problems(FIXED) <= allowed:
                unexpected += 1
        order = sorted(planted, key=lambda kind: (handling[kind][0] != FIXED, kind))
        results = tuple(
            QualityResult(
                kind, f"{handling[kind][0].lower()} {handling[kind][1]}", planted[kind], handled[kind]
            )
            for kind in order
        )
        return results, unexpected

    def _blind_spots(self) -> tuple[BlindSpotResult, ...]:
        observed: dict[str, Counter[str]] = {}
        planted: Counter[str] = Counter()
        for case in self._key.cases:
            if case.category != BLIND_SPOT:
                continue
            planted[case.case_type] += 1
            for row in case.rows:
                text = describe_observed(self._observations.row(row.ref.step_id, row.ref.row_number))
                observed.setdefault(case.case_type, Counter())[text] += 1
        return tuple(
            BlindSpotResult(case_type, planted[case_type], tuple(sorted(observed[case_type].items())))
            for case_type in planted
        )
