"""The JSON and Markdown scorecards (`var/reports/scorecard.json`, `scorecard.md`, SPEC 20.4).

Both are made from the same `Scorecard` as the console text. The JSON holds, per case type,
planted, as expected, missed and the list of missed case ids with what was observed; false alarms
and false holds by group; data quality by kind; blind spots; the privacy counts; and every gate
with whether it passed.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from onepledge_evaluation.scorecard.model import CaseTypeResult, Scorecard

type Json = bool | int | float | str | list[Json] | dict[str, Json] | None


def _case_document(result: CaseTypeResult) -> dict[str, Json]:
    return {
        "case_type": result.case_type,
        "category": result.category,
        "expected_outcome": result.expected_outcome,
        "planted": result.planted,
        "as_expected": result.as_expected,
        "missed": result.missed_count,
        "missed_case_ids": [missed.case_id for missed in result.missed],
        "missed_observed": [{"case_id": m.case_id, "observed": m.observed} for m in result.missed],
        "false_alarms": result.false_alarms,
    }


def scorecard_document(card: Scorecard) -> dict[str, Json]:
    """The scorecard as one JSON object."""
    return {
        "data_set": {
            "profile": card.profile,
            "seed": card.seed,
            "tape_rows": card.tape_rows,
            "tapes": card.tapes,
            "banks": card.banks,
        },
        "fraud": [_case_document(result) for result in card.fraud],
        "honest_lookalikes": [_case_document(result) for result in card.honest],
        "race_wins": dict(card.race_wins.items()),
        "blind_spots": [
            {
                "case_type": spot.case_type,
                "planted": spot.planted,
                "observed": [{"outcome": text, "count": count} for text, count in spot.observed],
            }
            for spot in card.blind_spots
        ],
        "data_quality": [
            {
                "kind": result.kind,
                "expected": result.expected,
                "planted": result.planted,
                "as_expected": result.as_expected,
                "not_as_expected": result.not_as_expected,
            }
            for result in card.quality
        ],
        "unexpected_fixes": card.unexpected_fixes,
        "baseline_rows": card.baseline_rows,
        "false_alarms": {"total": card.total_false_alarms, "by_group": dict(card.false_alarms.items())},
        "false_holds": {"total": card.total_false_holds, "by_group": dict(card.false_holds.items())},
        "rows_outcome_other": card.other_rows,
        "privacy": {
            "raw_values_in_traffic": card.privacy.traffic_hits,
            "raw_values_in_logs": card.privacy.log_hits,
            "identity_leaks_in_alerts": card.privacy.identity_leaks,
            "values_searched": card.privacy.values_searched,
            "log_files_scanned": card.privacy.files_scanned,
        },
        "gates": [{"name": gate.name, "passed": gate.passed, "detail": gate.detail} for gate in card.gates],
        "gates_passed": card.gates_passed,
        "all_gates_passed": card.passed,
    }


def render_json(card: Scorecard) -> str:
    """`scorecard.json`."""
    return json.dumps(scorecard_document(card), indent=2, sort_keys=False) + "\n"


def _table(headers: tuple[str, ...], rows: Sequence[tuple[str, ...]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return lines


def _cases_markdown(card: Scorecard) -> list[str]:
    fraud = [
        (r.case_type, r.expected_outcome, f"{r.planted:,}", f"{r.as_expected:,}", f"{r.missed_count:,}")
        for r in card.fraud
    ]
    honest = [
        (r.case_type, r.expected_outcome, f"{r.planted:,}", f"{r.as_expected:,}", f"{r.false_alarms:,}")
        for r in card.honest
    ]
    wins = ", ".join(f"{bank} {count:,}" for bank, count in card.race_wins.items()) or "none"
    lines = [
        "## Fraud cases",
        "",
        *_table(("Case type", "Expected outcome", "Planted", "As expected", "Missed"), fraud),
        "",
        f"Race wins (information, not a gate): {wins}.",
        "",
        "## Honest look-alikes",
        "",
        *_table(("Case type", "Expected outcome", "Planted", "As expected", "False alarms"), honest),
        "",
    ]
    missed = [m for r in (*card.fraud, *card.honest) for m in r.missed]
    if missed:
        lines += ["## Missed cases", "", *(f"- {m.case_id}: {m.observed}" for m in missed), ""]
    return lines


def _quality_markdown(card: Scorecard) -> list[str]:
    spots = [
        (s.case_type, f"{s.planted:,}", ", ".join(f"{c:,} {t}" for t, c in s.observed) + " (see SPEC 23)")
        for s in card.blind_spots
    ]
    quality = [(r.kind, r.expected, f"{r.planted:,}", f"{r.as_expected:,}") for r in card.quality]
    return [
        "## Known blind spots (reported, not graded)",
        "",
        *_table(("Case type", "Planted", "Observed"), spots),
        "",
        "## Data quality",
        "",
        *_table(("Kind", "Expected", "Planted", "As expected"), quality),
        "",
        f"Other rows with an unexpected fix: {card.unexpected_fixes:,}.",
        "",
    ]


def _measures_markdown(card: Scorecard) -> list[str]:
    measures = [
        ("Baseline rows", f"{card.baseline_rows:,}"),
        ("False alarms", f"{card.total_false_alarms:,}"),
        ("False holds", f"{card.total_false_holds:,}"),
        ("Rows with outcome OTHER", f"{card.other_rows:,}"),
        ("Raw values in registry and key holder traffic", f"{card.privacy.traffic_hits:,}"),
        ("Raw values in service logs", f"{card.privacy.log_hits:,}"),
        ("Identity leaks in alerts", f"{card.privacy.identity_leaks:,}"),
        ("Raw values searched", f"{card.privacy.values_searched:,}"),
        ("Log files scanned", f"{card.privacy.files_scanned:,}"),
    ]
    gates = [(g.name, "PASS" if g.passed else "FAIL", g.detail) for g in card.gates]
    return [
        "## Baseline, false alarms, false holds, privacy",
        "",
        *_table(("Measure", "Count"), measures),
        "",
        "## Gates",
        "",
        *_table(("Gate", "Result", "Detail"), gates),
        "",
        f"Gates: {card.gates_passed} of {len(card.gates)} passed.",
        "",
    ]


def render_markdown(card: Scorecard) -> str:
    """`scorecard.md`."""
    title = [
        "# OnePledge layer 1 scorecard",
        "",
        f"Data set: profile {card.profile}, seed {card.seed} ({card.tape_rows:,} tape rows, {card.tapes:,} "
        f"tapes, {card.banks:,} banks).",
        "",
    ]
    return "\n".join([*title, *_cases_markdown(card), *_quality_markdown(card), *_measures_markdown(card)])
