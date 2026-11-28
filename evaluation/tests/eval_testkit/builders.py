"""Builders of answer key documents, manifests and observed rows for the scorecard's unit tests.

The rows are made by hand for each test, from the rules of SPEC 20.4; nothing here is copied from a
run of the code under test.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TypedDict, Unpack

from onepledge_evaluation.dataset import Manifest, Step
from onepledge_evaluation.scorecard.answer_key import AnswerKey
from onepledge_evaluation.scorecard.observation import (
    Observations,
    ObservedAlert,
    ObservedRegistry,
    ObservedRow,
)

ALL_KINDS = [
    "ASSET",
    "VIN",
    "BORROWER",
    "AMOUNT_EXACT",
    "AMOUNT_100",
    "AMOUNT_1000",
    "DATE_DAY",
    "DATE_MONTH",
]
CHECKS = ("TITLE_EXISTS", "LIENHOLDER_MATCH", "PAYMENTS_RECEIVED", "CONTRACT_PRESENT")

type Json = dict[str, object]


DEFAULT_EXPECTATION: Json = {
    "disposition": "ACCEPTED",
    "cleaning_problems": [],
    "failed_checks": [],
    "failed_check_reasons": {},
    "match_kind": None,
    "match_basis": None,
    "kinds_matched_include": [],
    "kinds_matched_exclude": [],
    "alert": None,
}


def expected(outcome: str = "LOCKED", **fields: object) -> Json:
    """One `expected` object of the answer key: the defaults of a quiet accepted row, then `fields`
    by their answer key names."""
    return {**DEFAULT_EXPECTATION, "outcome": outcome, **fields}


def alert_expected(role: str, kind: str) -> Json:
    """The `alert` field of an expectation."""
    return {"role": role, "match_kind": kind}


def case_row(step: str, number: int, expectation: Json, bank: str = "HARBOR", role: str = "LOAN") -> Json:
    """One row of a planted case."""
    return {
        "role": role,
        "bank_code": bank,
        "step_id": step,
        "file": f"tapes/{bank}/{step}.csv",
        "row_number": number,
        "expected": expectation,
    }


def case(case_id: str, case_type: str, category: str, rows: Sequence[Json], race: str | None = None) -> Json:
    """One planted case."""
    return {
        "case_id": case_id,
        "case_type": case_type,
        "category": category,
        "rows": list(rows),
        "race_group": race,
    }


def messiness(kind: str, step: str, number: int, action: str, problem: str) -> Json:
    """One data quality row, at the bank HARBOR."""
    bank = "HARBOR"
    return {
        "kind": kind,
        "bank_code": bank,
        "step_id": step,
        "file": f"tapes/{bank}/{step}.csv",
        "row_number": number,
        "expected_action": action,
        "expected_problem": problem,
    }


def key(
    cases: Sequence[Json], quality: Sequence[Json] = (), inherent: Mapping[str, list[str]] | None = None
) -> AnswerKey:
    """An answer key from cases and data quality rows."""
    return AnswerKey.parse(
        {
            "generator_version": "1.0.1",
            "seed": 7,
            "profile": "small",
            "inherent_fixes": dict(inherent or {"F-ONE": [], "F-TWO": []}),
            "cases": list(cases),
            "messiness": list(quality),
            "baseline": {"expected": {"disposition": "ACCEPTED", "outcome": "LOCKED", "alert": None}},
        }
    )


def manifest(rows: Mapping[str, int], banks: Mapping[str, str] | None = None) -> Manifest:
    """A manifest whose steps have these row counts; every step is a pledge of facility F-ONE."""
    steps = tuple(
        Step(
            step,
            None,
            (banks or {}).get(step, "HARBOR"),
            "F-ONE",
            "PLEDGE",
            "2026-10-15",
            f"tapes/{step}.csv",
            "ANALYST",
            None,
            count,
        )
        for step, count in rows.items()
    )
    return Manifest(7, "small", steps)


def alert(role: str, kind: str, case_id: str = "case-1", basis: str = "ASSET") -> ObservedAlert:
    """An observed alert."""
    return ObservedAlert(f"alert-{case_id}-{role}", case_id, role, kind, basis, "NEW", frozenset())


class RowOptions(TypedDict, total=False):
    """The optional parts of an observed row."""

    bank: str
    disposition: str
    issues: Sequence[tuple[str, str]]
    fail: Mapping[str, str]
    kind: str
    basis: str
    kinds: Sequence[str]
    case_id: str
    alerts: Sequence[ObservedAlert]


def row(step: str, number: int, result: str | None = "LOCKED", **options: Unpack[RowOptions]) -> ObservedRow:
    """An observed row: checks PASS unless named in `fail` (check type to reason), and a registry item
    with `result` unless it is None."""
    disposition = options.get("disposition", "ACCEPTED_NEW")
    failing = dict(options.get("fail", {}))
    checks = (
        {check: ("FAIL", failing[check]) if check in failing else ("PASS", "OK") for check in CHECKS}
        if disposition != "REJECTED"
        else {}
    )
    registry = None
    if result is not None:
        registry = ObservedRegistry(
            result,
            options.get("kind"),
            options.get("basis"),
            frozenset(options.get("kinds", ())),
            options.get("case_id"),
        )
    loan = None if disposition == "REJECTED" else f"loan-{step}-{number}"
    return ObservedRow(
        step,
        options.get("bank", "HARBOR"),
        number,
        disposition,
        loan,
        tuple(options.get("issues", ())),
        checks,
        registry,
        tuple(options.get("alerts", ())),
    )


def observations(
    rows: Sequence[ObservedRow], alerts: Mapping[str, Sequence[Json]] | None = None
) -> Observations:
    """Observations from rows."""
    return Observations(
        {(r.step_id, r.row_number): r for r in rows}, {b: tuple(a) for b, a in (alerts or {}).items()}, {}
    )
