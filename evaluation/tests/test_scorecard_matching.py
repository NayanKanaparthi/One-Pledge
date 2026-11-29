"""The row matcher and the race matcher (SPEC 20.4, SPEC_DECISIONS 1 and 4), condition by condition."""

from __future__ import annotations

import pytest

from eval_testkit.builders import ALL_KINDS, alert, alert_expected, expected, row
from onepledge_evaluation.scorecard.answer_key import RowExpectation
from onepledge_evaluation.scorecard.matching import race_mismatches, row_mismatches
from onepledge_evaluation.scorecard.observation import ObservedAlert, ObservedRow

pytestmark = pytest.mark.unit


def expect(outcome: str = "LOCKED", **fields: object) -> RowExpectation:
    return RowExpectation.parse(expected(outcome, **fields))


EXACT_COPY = expect(
    "CONFLICT",
    match_kind="EXACT",
    match_basis="ASSET",
    kinds_matched_include=ALL_KINDS,
    alert=alert_expected("CLAIMANT", "EXACT"),
)


def test_a_quiet_locked_row_matches_a_quiet_expectation() -> None:
    assert row_mismatches(expect(), row("S01", 1)) == []


def test_an_unreported_row_is_a_miss() -> None:
    assert row_mismatches(expect(), None) == ["row not reported"]


def test_an_exact_copy_matches_with_its_one_claimant_alert() -> None:
    observed = row(
        "S08",
        3,
        "CONFLICT",
        kind="EXACT",
        basis="ASSET",
        kinds=ALL_KINDS,
        alerts=[alert("CLAIMANT", "EXACT")],
    )
    assert row_mismatches(EXACT_COPY, observed) == []


@pytest.mark.parametrize(
    ("alerts", "failure"),
    [
        ([], "alert"),
        ([alert("HOLDER", "EXACT")], "alert"),
        ([alert("CLAIMANT", "LIKELY")], "alert"),
        ([alert("CLAIMANT", "EXACT"), alert("CLAIMANT", "EXACT", "case-2")], "alert"),
    ],
    ids=["missing", "wrong role", "wrong kind", "one too many"],
)
def test_the_alert_must_be_exactly_the_expected_one(alerts: list[ObservedAlert], failure: str) -> None:
    observed = row("S08", 3, "CONFLICT", kind="EXACT", basis="ASSET", kinds=ALL_KINDS, alerts=alerts)
    assert row_mismatches(EXACT_COPY, observed) == [failure]


def test_a_row_expected_quiet_with_an_alert_misses_the_alert_condition() -> None:
    assert row_mismatches(expect(), row("S01", 1, alerts=[alert("HOLDER", "EXACT")])) == ["alert"]


def test_kinds_that_must_match_are_a_subset_and_kinds_that_must_not_are_disjoint() -> None:
    likely = expect(
        "CONFLICT",
        match_kind="LIKELY",
        match_basis="ASSET",
        kinds_matched_include=["ASSET", "VIN"],
        kinds_matched_exclude=["AMOUNT_EXACT"],
        alert=alert_expected("CLAIMANT", "LIKELY"),
    )
    good = row(
        "S09",
        1,
        "CONFLICT",
        kind="LIKELY",
        basis="ASSET",
        kinds=["ASSET", "VIN", "BORROWER"],
        alerts=[alert("CLAIMANT", "LIKELY")],
    )
    assert row_mismatches(likely, good) == []
    excluded = row(
        "S09",
        1,
        "CONFLICT",
        kind="LIKELY",
        basis="ASSET",
        kinds=["ASSET", "VIN", "AMOUNT_EXACT"],
        alerts=[alert("CLAIMANT", "LIKELY")],
    )
    assert row_mismatches(likely, excluded) == ["match"]
    missing = row(
        "S09",
        1,
        "CONFLICT",
        kind="LIKELY",
        basis="ASSET",
        kinds=["ASSET"],
        alerts=[alert("CLAIMANT", "LIKELY")],
    )
    assert row_mismatches(likely, missing) == ["match"]


def test_the_basis_must_be_equal() -> None:
    fields = expect(
        "CONFLICT", match_kind="LIKELY", match_basis="FIELDS", alert=alert_expected("CLAIMANT", "LIKELY")
    )
    observed = row("S09", 1, "CONFLICT", kind="LIKELY", basis="ASSET", alerts=[alert("CLAIMANT", "LIKELY")])
    assert row_mismatches(fields, observed) == ["match"]


def test_a_held_row_matches_its_failed_checks_and_reasons() -> None:
    held = expect(
        "HELD_LOCAL",
        failed_checks=["TITLE_EXISTS", "PAYMENTS_RECEIVED"],
        failed_check_reasons={"TITLE_EXISTS": "NO_TITLE_RECORD", "PAYMENTS_RECEIVED": "NO_PAYMENT_IN_WINDOW"},
    )
    observed = row(
        "S10", 2, None, fail={"TITLE_EXISTS": "NO_TITLE_RECORD", "PAYMENTS_RECEIVED": "NO_PAYMENT_IN_WINDOW"}
    )
    assert observed.outcome == "HELD_LOCAL"
    assert row_mismatches(held, observed) == []
    wrong_reason = row(
        "S10", 2, None, fail={"TITLE_EXISTS": "TITLE_PENDING", "PAYMENTS_RECEIVED": "NO_PAYMENT_IN_WINDOW"}
    )
    assert row_mismatches(held, wrong_reason) == ["failed checks"]
    one_more = row(
        "S10",
        2,
        None,
        fail={
            "TITLE_EXISTS": "NO_TITLE_RECORD",
            "PAYMENTS_RECEIVED": "NO_PAYMENT_IN_WINDOW",
            "CONTRACT_PRESENT": "NO_CONTRACT",
        },
    )
    assert row_mismatches(held, one_more) == ["failed checks"]


def test_a_rejected_row_needs_its_expected_problems_among_the_observed_ones() -> None:
    rejected = expect("REJECTED", disposition="REJECTED", cleaning_problems=["VIN_CHECK_DIGIT_INVALID"])
    observed = row(
        "S09",
        4,
        None,
        disposition="REJECTED",
        issues=[("VIN_CHECK_DIGIT_INVALID", "REJECTED"), ("AMOUNT_UNPARSEABLE", "REJECTED")],
    )
    assert observed.outcome == "REJECTED"
    assert row_mismatches(rejected, observed) == []
    other = row("S09", 4, None, disposition="REJECTED", issues=[("AMOUNT_UNPARSEABLE", "REJECTED")])
    assert row_mismatches(rejected, other) == ["cleaning problems"]
    accepted = row("S09", 4, "LOCKED")
    assert row_mismatches(rejected, accepted) == ["disposition", "outcome", "cleaning problems"]


def test_fixed_problems_of_an_accepted_row_lie_between_the_expected_and_the_inherent_fixes() -> None:
    """SPEC_DECISIONS 1: E <= O <= E | I."""
    quiet = expect()
    inherent = frozenset({"BORROWER_REF_NORMALISED"})
    lakeside = row("S02", 1, issues=[("BORROWER_REF_NORMALISED", "FIXED")])
    assert row_mismatches(quiet, lakeside, inherent=inherent) == []
    assert row_mismatches(quiet, lakeside) == ["cleaning problems"]
    fixed = frozenset({"VIN_CASE_NORMALISED"})
    both = row("S02", 1, issues=[("BORROWER_REF_NORMALISED", "FIXED"), ("VIN_CASE_NORMALISED", "FIXED")])
    assert row_mismatches(quiet, both, fixed, inherent) == []
    assert row_mismatches(quiet, lakeside, fixed, inherent) == ["cleaning problems"]


def test_an_accepted_row_with_a_rejected_issue_misses() -> None:
    observed = row("S01", 1, issues=[("WHITESPACE_TRIMMED", "REJECTED")])
    assert row_mismatches(expect(), observed) == ["cleaning problems"]


def test_a_row_with_no_registry_item_and_no_failed_check_is_other() -> None:
    observed = row("S01", 1, None)
    assert observed.outcome == "OTHER"
    assert row_mismatches(expect(), observed) == ["outcome"]


def test_a_registry_result_outside_the_three_is_other() -> None:
    assert row("S01", 1, "REJECTED").outcome == "OTHER"


def winner(bank: str = "HARBOR") -> ObservedRow:
    return row("S14", 1, "LOCKED", bank=bank, alerts=[alert("HOLDER", "EXACT", "race")])


def loser(bank: str = "CALDER", kinds: list[str] | None = None) -> ObservedRow:
    return row(
        "S15",
        1,
        "CONFLICT",
        bank=bank,
        kind="EXACT",
        basis="ASSET",
        kinds=ALL_KINDS if kinds is None else kinds,
        case_id="race",
        alerts=[alert("CLAIMANT", "EXACT", "race")],
    )


def test_a_race_with_one_lock_and_one_exact_conflict_on_one_case_is_as_expected() -> None:
    failures, won = race_mismatches([winner(), loser()])
    assert failures == [] and won == "HARBOR"
    failures, won = race_mismatches([loser("HARBOR"), winner("CALDER")])
    assert failures == [] and won == "CALDER"


def test_races_that_are_not_one_lock_and_one_conflict_miss() -> None:
    assert race_mismatches([winner(), winner("CALDER")])[0] == ["outcomes LOCKED, LOCKED"]
    assert race_mismatches([winner(), None])[0] == ["row not reported"]
    partial = loser(kinds=["ASSET", "VIN"])
    assert race_mismatches([winner(), partial])[0] == ["kinds matched"]
    quiet_winner = row("S14", 1, "LOCKED")
    assert race_mismatches([quiet_winner, loser()])[0] == ["alerts"]
    held = row("S14", 1, None, fail={"TITLE_EXISTS": "NO_TITLE_RECORD"})
    assert race_mismatches([held, loser()])[0] == ["disposition or checks"]
