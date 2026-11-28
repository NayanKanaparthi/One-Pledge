"""The scorecard's metrics, gates and renderings on a small world built by hand (SPEC 20.4).

The world: an exact copy across two banks, a loan held by local checks, a pair of honest look-alikes,
a blind spot, a race pair, a fixed data quality row and a baseline row. Each test changes one
observation and checks that exactly the number it should moves, and that the three renderings
show the same numbers.
"""

from __future__ import annotations

import collections
import json
import re
from dataclasses import replace

import pytest

from eval_testkit.builders import (
    ALL_KINDS,
    alert,
    alert_expected,
    case,
    case_row,
    expected,
    key,
    manifest,
    messiness,
    observations,
    row,
)
from onepledge_evaluation.scorecard.answer_key import AnswerKey
from onepledge_evaluation.scorecard.metrics import ScorecardBuilder, describe_expected
from onepledge_evaluation.scorecard.model import PrivacyResult, Scorecard
from onepledge_evaluation.scorecard.observation import ObservedRow
from onepledge_evaluation.scorecard.render_documents import render_json, render_markdown, scorecard_document
from onepledge_evaluation.scorecard.render_text import WIDTH, render_text

pytestmark = pytest.mark.unit

STEPS = manifest({"S01": 5, "S02": 3, "S03": 1, "S04": 1}, {"S02": "NORTHGATE", "S04": "CALDER"})
CLEAN = PrivacyResult(0, 0, 0, 10, 7)


def world_key() -> AnswerKey:
    exact = case(
        "EXACT-1",
        "COPIED",
        "FRAUD",
        [
            case_row("S01", 1, expected(alert=alert_expected("HOLDER", "EXACT")), role="ORIGINAL"),
            case_row(
                "S02",
                1,
                expected(
                    "CONFLICT",
                    match_kind="EXACT",
                    match_basis="ASSET",
                    kinds_matched_include=ALL_KINDS,
                    alert=alert_expected("CLAIMANT", "EXACT"),
                ),
                bank="NORTHGATE",
                role="COPY",
            ),
        ],
    )
    held = case(
        "HELD-1",
        "NO_TITLE",
        "FRAUD",
        [
            case_row(
                "S01",
                2,
                expected(
                    "HELD_LOCAL",
                    failed_checks=["TITLE_EXISTS"],
                    failed_check_reasons={"TITLE_EXISTS": "NO_TITLE_RECORD"},
                ),
            )
        ],
    )
    honest = case(
        "PAIR-1",
        "TWO_CARS",
        "HONEST_LOOKALIKE",
        [
            case_row("S01", 3, expected(), role="CAR_A"),
            case_row("S02", 2, expected(), bank="NORTHGATE", role="CAR_B"),
        ],
    )
    blind = case("BLIND-1", "BLIND", "BLIND_SPOT", [case_row("S02", 3, expected(), bank="NORTHGATE")])
    race = case(
        "RACE-1",
        "RACED",
        "FRAUD",
        [
            case_row("S03", 1, expected("LOCKED_OR_CONFLICT"), role="CONTENDER"),
            case_row("S04", 1, expected("LOCKED_OR_CONFLICT"), bank="CALDER", role="CONTENDER"),
        ],
        race="RACE",
    )
    quality = [messiness("M_LOWER", "S01", 4, "FIXED", "VIN_CASE_NORMALISED")]
    return key([exact, held, honest, blind, race], quality)


def world_rows() -> list[ObservedRow]:
    return [
        row("S01", 1, alerts=[alert("HOLDER", "EXACT", "c1")]),
        row(
            "S02",
            1,
            "CONFLICT",
            bank="NORTHGATE",
            kind="EXACT",
            basis="ASSET",
            kinds=ALL_KINDS,
            case_id="c1",
            alerts=[alert("CLAIMANT", "EXACT", "c1")],
        ),
        row("S01", 2, None, fail={"TITLE_EXISTS": "NO_TITLE_RECORD"}),
        row("S01", 3),
        row("S02", 2, bank="NORTHGATE"),
        row("S02", 3, bank="NORTHGATE"),
        row("S03", 1, alerts=[alert("HOLDER", "EXACT", "r1")]),
        row(
            "S04",
            1,
            "CONFLICT",
            bank="CALDER",
            kind="EXACT",
            basis="ASSET",
            kinds=ALL_KINDS,
            case_id="r1",
            alerts=[alert("CLAIMANT", "EXACT", "r1")],
        ),
        row("S01", 4, issues=[("VIN_CASE_NORMALISED", "FIXED")]),
        row("S01", 5),
    ]


def build(rows: list[ObservedRow], privacy: PrivacyResult = CLEAN) -> Scorecard:
    return ScorecardBuilder(world_key(), STEPS, observations(rows)).build(privacy)


def changed(number: tuple[str, int], new: ObservedRow | None) -> list[ObservedRow]:
    rows = [r for r in world_rows() if (r.step_id, r.row_number) != number]
    return rows if new is None else [*rows, new]


def failed_gates(card: Scorecard) -> list[str]:
    return [gate.name for gate in card.gates if not gate.passed]


def test_a_run_that_matches_the_key_passes_every_gate_with_measured_counts() -> None:
    card = build(world_rows())
    assert failed_gates(card) == []
    assert card.gates_passed == len(card.gates) == 8
    assert [(r.case_type, r.planted, r.as_expected, r.missed_count) for r in card.fraud] == [
        ("COPIED", 1, 1, 0),
        ("NO_TITLE", 1, 1, 0),
        ("RACED", 1, 1, 0),
    ]
    assert [(r.case_type, r.planted, r.as_expected, r.false_alarms) for r in card.honest] == [
        ("TWO_CARS", 1, 1, 0)
    ]
    assert card.race_wins == {"HARBOR": 1}
    assert [(q.kind, q.planted, q.as_expected) for q in card.quality] == [("M_LOWER", 1, 1)]
    assert card.blind_spots[0].observed == (("locked with no alert", 1),)
    assert (card.tape_rows, card.tapes, card.banks, card.baseline_rows, card.other_rows) == (10, 4, 3, 1, 0)


def test_an_alert_on_an_honest_look_alike_is_a_false_alarm_and_a_miss() -> None:
    card = build(changed(("S01", 3), row("S01", 3, alerts=[alert("HOLDER", "LIKELY", "c9")])))
    assert card.false_alarms == {"TWO_CARS": 1}
    assert card.honest[0].false_alarms == 1 and card.honest[0].missed_count == 1
    assert "alert" in card.honest[0].missed[0].observed
    assert failed_gates(card) == ["Every honest look-alike as expected", "Zero false alarms"]


def test_a_held_baseline_row_is_a_false_hold() -> None:
    card = build(changed(("S01", 5), row("S01", 5, None, fail={"PAYMENTS_RECEIVED": "NO_PAYMENT_IN_WINDOW"})))
    assert card.false_holds == {"BASELINE": 1}
    assert failed_gates(card) == ["Zero false holds"]


def test_a_conflict_on_a_baseline_row_is_a_false_alarm() -> None:
    card = build(changed(("S01", 5), row("S01", 5, "CONFLICT", kind="EXACT", basis="ASSET")))
    assert card.false_alarms == {"BASELINE": 1}
    assert failed_gates(card) == ["Zero false alarms"]


def test_a_row_the_bank_did_not_report_counts_as_other_and_misses_its_case() -> None:
    card = build(changed(("S02", 1), None))
    assert card.other_rows == 1
    assert card.fraud[0].missed[0].case_id == "EXACT-1"
    assert "row not reported" in card.fraud[0].missed[0].observed
    assert failed_gates(card) == ["Every fraud case as expected", "Zero rows with outcome OTHER"]


def test_a_race_where_both_banks_lock_is_missed() -> None:
    card = build(changed(("S04", 1), row("S04", 1, bank="CALDER")))
    assert card.fraud[2].missed_count == 1 and card.race_wins == {}
    assert "Every fraud case as expected" in failed_gates(card)


def test_an_unhandled_data_quality_row_and_an_unexpected_fix_fail_the_quality_gate() -> None:
    card = build(changed(("S01", 4), row("S01", 4)))
    assert card.quality[0].not_as_expected == 1
    assert failed_gates(card) == ["Every data quality row as expected"]
    surprise = build(changed(("S01", 5), row("S01", 5, issues=[("WHITESPACE_TRIMMED", "FIXED")])))
    assert surprise.unexpected_fixes == 1
    assert failed_gates(surprise) == ["Every data quality row as expected"]


def test_raw_values_and_identity_leaks_fail_their_gates() -> None:
    card = build(world_rows(), PrivacyResult(2, 1, 0, 10, 7))
    assert failed_gates(card) == ["Privacy counts zero"]
    assert failed_gates(build(world_rows(), PrivacyResult(0, 0, 1, 10, 7))) == ["Identity leakage zero"]


def test_expected_outcomes_are_described_from_the_key() -> None:
    descriptions = {c.case_type: describe_expected(c) for c in world_key().cases}
    assert descriptions == {
        "COPIED": "registry EXACT",
        "NO_TITLE": "held by local checks",
        "TWO_CARS": "locked, no alert",
        "BLIND": "locked, no alert",
        "RACED": "one lock, one conflict",
    }


def test_the_console_text_fits_100_columns_and_says_how_many_gates_passed() -> None:
    text = render_text(build(world_rows()))
    assert all(len(line) <= WIDTH for line in text.splitlines())
    assert text.isascii()
    assert text.rstrip().endswith("Gates: 8 of 8 passed")
    assert "COPIED" in text and "Race wins (information, not a gate): HARBOR 1" in text


def test_a_failing_gate_is_named_in_every_rendering() -> None:
    card = build(changed(("S01", 5), row("S01", 5, None, fail={"TITLE_EXISTS": "NO_TITLE_RECORD"})))
    text, markdown = render_text(card), render_markdown(card)
    document = json.loads(render_json(card))
    assert "FAIL  Zero false holds: 1 false holds" in text
    assert "| Zero false holds | FAIL |" in markdown
    assert [g["name"] for g in document["gates"] if not g["passed"]] == ["Zero false holds"]
    assert document["all_gates_passed"] is False and "Gates: 7 of 8 passed" in text


def test_the_json_document_carries_the_numbers_of_the_text() -> None:
    card = build(changed(("S02", 1), None))
    document = json.loads(render_json(card))
    assert document == json.loads(json.dumps(scorecard_document(card)))
    fraud = {item["case_type"]: item for item in document["fraud"]}
    assert fraud["COPIED"]["missed"] == 1 and fraud["COPIED"]["missed_case_ids"] == ["EXACT-1"]
    assert document["rows_outcome_other"] == card.other_rows == 1
    assert document["baseline_rows"] == card.baseline_rows
    assert document["privacy"] == {
        "raw_values_in_traffic": 0,
        "raw_values_in_logs": 0,
        "identity_leaks_in_alerts": 0,
        "values_searched": 10,
        "log_files_scanned": 7,
    }
    assert f"Rows with outcome OTHER: {card.other_rows:,}" in render_text(card)


def test_counts_use_thousands_separators() -> None:
    card = replace(build(world_rows()), baseline_rows=4374)
    assert "Baseline rows: 4,374" in render_text(card)


def _numbers(text: str) -> collections.Counter[str]:
    return collections.Counter(re.findall(r"(?<![\w-])\d[\d,]*", text))


def test_every_number_of_the_text_is_in_the_markdown_too() -> None:
    card = replace(build(changed(("S02", 1), None)), privacy=PrivacyResult(0, 0, 0, 5004, 7))
    missing = _numbers(render_text(card)) - _numbers(render_markdown(card))
    assert missing == collections.Counter()
