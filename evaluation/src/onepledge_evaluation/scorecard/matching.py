"""The row matcher and the race case matcher of the scorecard (SPEC 20.4, SPEC_DECISIONS 1 and 4).

A row matches its expectation when every condition of SPEC 20.4 holds: disposition, outcome,
cleaning problems (expected problems a subset of the observed ones for a rejected row; for an
accepted row the observed FIXED problems `O` satisfy `E <= O <= E | I`, with `I` the inherent fixes
of the row's facility), the failed check set and its reason codes, match kind and basis, the kinds
that must and must not have matched, and the alert expectation (exactly that one alert, or none).
`row_mismatches` returns the name of every condition that fails, so a missed case says why. A race
case is graded as a whole (`race_mismatches`).
"""

from __future__ import annotations

from collections.abc import Sequence

from onepledge_evaluation.scorecard.answer_key import FIXED, REJECTED, RowExpectation
from onepledge_evaluation.scorecard.observation import ObservedRow

# The eight token kinds of the contracts (TokenKind): a verbatim copy matches on all of them.
TOKEN_KINDS = frozenset(
    {"ASSET", "VIN", "BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH"}
)
LOCKED, CONFLICT = "LOCKED", "CONFLICT"
PAIR = 2  # a race case is one row at each of two banks
HOLDER, CLAIMANT, EXACT, ASSET = "HOLDER", "CLAIMANT", "EXACT", "ASSET"


def _cleaning_holds(
    expected: RowExpectation, observed: ObservedRow, fixed: frozenset[str], inherent: frozenset[str]
) -> bool:
    if expected.disposition == REJECTED:
        return expected.cleaning_problems <= observed.problems()
    wanted = expected.cleaning_problems | fixed
    seen = observed.problems(FIXED)
    return not observed.problems(REJECTED) and wanted <= seen <= wanted | inherent


def _checks_hold(expected: RowExpectation, observed: ObservedRow) -> bool:
    if observed.failed_checks != expected.failed_checks:
        return False
    return all(
        observed.checks.get(kind, ("", ""))[1] == reason
        for kind, reason in expected.failed_check_reasons.items()
    )


def _registry_holds(expected: RowExpectation, observed: ObservedRow) -> bool:
    registry = observed.registry
    kind = registry.match_kind if registry is not None else None
    basis = registry.match_basis if registry is not None else None
    kinds = registry.kinds_matched if registry is not None else frozenset()
    return (
        kind == expected.match_kind
        and basis == expected.match_basis
        and expected.kinds_include <= kinds
        and not expected.kinds_exclude & kinds
    )


def _alert_holds(expected: RowExpectation, observed: ObservedRow) -> bool:
    if expected.alert is None:
        return not observed.alerts
    if len(observed.alerts) != 1:
        return False
    alert = observed.alerts[0]
    return alert.role == expected.alert.role and alert.match_kind == expected.alert.match_kind


def row_mismatches(
    expected: RowExpectation,
    observed: ObservedRow | None,
    fixed: frozenset[str] = frozenset(),
    inherent: frozenset[str] = frozenset(),
) -> list[str]:
    """The conditions of SPEC 20.4 that the observed row fails; empty when it is as expected.

    `fixed` holds the FIXED problems the key's data quality list adds to the row, `inherent` the
    inherent fixes of the row's facility (SPEC_DECISIONS 1).
    """
    if observed is None:
        return ["row not reported"]
    failures = []
    if (observed.disposition == REJECTED) != (expected.disposition == REJECTED):
        failures.append("disposition")
    if observed.outcome != expected.outcome:
        failures.append("outcome")
    if not _cleaning_holds(expected, observed, fixed, inherent):
        failures.append("cleaning problems")
    if not _checks_hold(expected, observed):
        failures.append("failed checks")
    if not _registry_holds(expected, observed):
        failures.append("match")
    if not _alert_holds(expected, observed):
        failures.append("alert")
    return failures


def _accepted_clean(row: ObservedRow) -> bool:
    return row.disposition != REJECTED and not row.failed_checks


def _single_alert(row: ObservedRow, role: str) -> str | None:
    """The case id of the row's one alert when it has exactly one, of `role` and kind EXACT."""
    if len(row.alerts) != 1:
        return None
    alert = row.alerts[0]
    return alert.case_id if alert.role == role and alert.match_kind == EXACT else None


def race_mismatches(rows: Sequence[ObservedRow | None]) -> tuple[list[str], str | None]:
    """Why a race case is not as expected (empty when it is), and the bank that holds the lock.

    As expected only when both rows were accepted with no failed check, exactly one is LOCKED with
    one HOLDER EXACT alert, the other is CONFLICT, EXACT, ASSET with all eight kinds matched and one
    CLAIMANT EXACT alert, and both alerts name the same case (SPEC_DECISIONS 4).
    """
    present = [row for row in rows if row is not None]
    if len(present) != len(rows) or len(present) != PAIR:
        return ["row not reported"], None
    if not all(_accepted_clean(row) for row in present):
        return ["disposition or checks"], None
    locked = [row for row in present if row.outcome == LOCKED]
    conflict = [row for row in present if row.outcome == CONFLICT]
    if len(locked) != 1 or len(conflict) != 1:
        return [f"outcomes {', '.join(sorted(row.outcome for row in present))}"], None
    winner, loser = locked[0], conflict[0]
    registry = loser.registry
    failures = []
    if registry is None or (registry.match_kind, registry.match_basis) != (EXACT, ASSET):
        failures.append("match")
    elif registry.kinds_matched != TOKEN_KINDS:
        failures.append("kinds matched")
    holder_case, claimant_case = _single_alert(winner, HOLDER), _single_alert(loser, CLAIMANT)
    if holder_case is None or claimant_case is None or holder_case != claimant_case:
        failures.append("alerts")
    return failures, winner.bank_code
