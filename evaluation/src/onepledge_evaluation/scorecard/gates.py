"""The eight gates of the scorecard (SPEC 20.4). `scorecard` exits 1 when any fails, unless
`--no-enforce`; a failing gate is shown by name with what failed."""

from __future__ import annotations

from onepledge_evaluation.scorecard.model import CaseTypeResult, Gate, Scorecard


def _cases_gate(name: str, results: tuple[CaseTypeResult, ...]) -> Gate:
    missed = [f"{result.case_type} {result.missed_count}" for result in results if result.missed_count]
    planted = sum(result.planted for result in results)
    detail = f"{planted:,} planted, all as expected" if not missed else "missed: " + ", ".join(missed)
    return Gate(name, not missed, detail)


def _zero(name: str, count: int, what: str) -> Gate:
    return Gate(name, count == 0, f"{count:,} {what}")


def gates(card: Scorecard) -> tuple[Gate, ...]:
    """Every gate of SPEC 20.4, in the order the scorecard prints them."""
    quality_misses = sum(result.not_as_expected for result in card.quality) + card.unexpected_fixes
    privacy = card.privacy
    return (
        _cases_gate("Every fraud case as expected", card.fraud),
        _cases_gate("Every honest look-alike as expected", card.honest),
        _zero("Zero false alarms", card.total_false_alarms, "false alarms"),
        _zero("Zero false holds", card.total_false_holds, "false holds"),
        _zero("Every data quality row as expected", quality_misses, "data quality rows not as expected"),
        _zero("Privacy counts zero", privacy.traffic_hits + privacy.log_hits, "raw values found"),
        _zero("Identity leakage zero", privacy.identity_leaks, "alerts naming another bank"),
        _zero("Zero rows with outcome OTHER", card.other_rows, "rows with outcome OTHER"),
    )
