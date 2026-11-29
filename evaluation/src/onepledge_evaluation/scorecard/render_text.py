"""The console scorecard (SPEC 20.4): ASCII, at most 100 columns, counts with thousands separators.

The sections and columns are those of SPEC 20.4. Every number comes from the `Scorecard`; the
Markdown and JSON renderings are made from the same object.
"""

from __future__ import annotations

import textwrap
from collections.abc import Mapping

from onepledge_evaluation.scorecard.model import BASELINE, CaseTypeResult, Scorecard

WIDTH = 100
NAME, OUTCOME, NUMBER, MIDDLE, LAST = 38, 27, 8, 13, 13
QUALITY_KIND, QUALITY_EXPECTED = 24, 36
SPEC_23 = "(see SPEC 23)"


def _row(name: str, outcome: str, *numbers: str) -> str:
    cells = [name.ljust(NAME), outcome.ljust(OUTCOME), numbers[0].rjust(NUMBER - 1)]
    cells += [numbers[1].rjust(MIDDLE)] if len(numbers) > 1 else []
    cells += [number.rjust(LAST) for number in numbers[2:]]
    return "".join(cells).rstrip()


def _quality_row(kind: str, expected: str, planted: str, as_expected: str) -> str:
    return (
        kind.ljust(QUALITY_KIND)
        + expected.ljust(QUALITY_EXPECTED)
        + planted.rjust(NUMBER - 1)
        + as_expected.rjust(MIDDLE)
    )


def _wrapped(text: str, indent: str = "  ") -> list[str]:
    return textwrap.wrap(
        text, WIDTH, initial_indent=indent, subsequent_indent=indent + "  ", break_long_words=True
    )


def _cases(title: str, last: str, results: tuple[CaseTypeResult, ...], honest: bool) -> list[str]:
    lines = [_row(title, "Expected outcome", "Planted", "As expected", last)]
    for result in results:
        tail = result.false_alarms if honest else result.missed_count
        lines.append(
            _row(
                result.case_type,
                result.expected_outcome,
                f"{result.planted:,}",
                f"{result.as_expected:,}",
                f"{tail:,}",
            )
        )
    for result in results:
        for missed in result.missed:
            lines.extend(_wrapped(f"missed {missed.case_id}: {missed.observed}"))
    return lines


def _groups(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{group} {count:,}" for group, count in counts.items()) or "none"


def render_text(card: Scorecard) -> str:
    """The console scorecard as one text, every line at most 100 columns."""
    lines = [
        "OnePledge layer 1 scorecard",
        f"Data set: profile {card.profile}, seed {card.seed} ({card.tape_rows:,} tape rows, "
        f"{card.tapes:,} tapes, "
        f"{card.banks:,} banks)",
        "",
        *_cases("Fraud cases", "Missed", card.fraud, honest=False),
    ]
    if card.race_wins:
        lines.append("  Race wins (information, not a gate): " + _groups(card.race_wins))
    lines += ["", *_cases("Honest look-alikes", "False alarms", card.honest, honest=True), ""]
    lines.append("Known blind spots (reported, not graded) Observed")
    for spot in card.blind_spots:
        observed = ", ".join(f"{count:,} {text}" for text, count in spot.observed)
        lines.append(f"{spot.case_type.ljust(NAME)}  {spot.planted:,} planted, {observed} {SPEC_23}")
    lines += ["", _quality_row("Data quality", "Expected handling", "Planted", "As expected")]
    for result in card.quality:
        lines.append(
            _quality_row(result.kind, result.expected, f"{result.planted:,}", f"{result.as_expected:,}")
        )
    lines.append(f"Other rows with an unexpected fix: {card.unexpected_fixes:,}")
    lines += [
        "",
        f"Baseline rows: {card.baseline_rows:,}   false alarms: {card.false_alarms.get(BASELINE, 0):,}   "
        f"false holds: {card.false_holds.get(BASELINE, 0):,}",
        f"False alarms by group: {_groups(card.false_alarms)}   "
        f"false holds by group: {_groups(card.false_holds)}",
        f"Rows with outcome OTHER: {card.other_rows:,}",
        f"Privacy: raw values in registry and key holder traffic: {card.privacy.traffic_hits:,}   "
        f"in service logs: {card.privacy.log_hits:,}",
        f"         identity leaks in alerts: {card.privacy.identity_leaks:,}",
        f"         ({card.privacy.values_searched:,} raw values searched in the doubles' traffic and "
        f"{card.privacy.files_scanned:,} log files)",
        "",
    ]
    for gate in card.gates:
        lines.extend(_wrapped(f"{'PASS' if gate.passed else 'FAIL'}  {gate.name}: {gate.detail}", ""))
    lines.append(f"Gates: {card.gates_passed} of {len(card.gates)} passed")
    fitted = [part for line in lines for part in (_wrapped(line, "") if len(line) > WIDTH else [line])]
    return "\n".join(fitted) + "\n"
