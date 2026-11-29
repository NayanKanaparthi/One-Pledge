"""The scorecard as data: every number the three renderings show (SPEC 20.4).

Every field is measured from the run (the observations) and the answer key; none is a literal. The
console, Markdown and JSON renderings are all made from one `Scorecard`, so they cannot disagree.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

FRAUD, HONEST, BLIND_SPOT = "FRAUD", "HONEST_LOOKALIKE", "BLIND_SPOT"
BASELINE = "BASELINE"


@dataclass(frozen=True)
class MissedCase:
    """A planted case that was not as expected, and what was observed instead (codes only)."""

    case_id: str
    observed: str


@dataclass(frozen=True)
class CaseTypeResult:
    """One case type: planted, as expected, missed, and for honest look-alikes the false alarms."""

    case_type: str
    category: str
    expected_outcome: str
    planted: int
    as_expected: int
    missed: tuple[MissedCase, ...]
    false_alarms: int

    @property
    def missed_count(self) -> int:
        """Planted cases that were not as expected."""
        return len(self.missed)


@dataclass(frozen=True)
class QualityResult:
    """One data quality kind: planted rows and how many were handled as expected."""

    kind: str
    expected: str
    planted: int
    as_expected: int

    @property
    def not_as_expected(self) -> int:
        """Planted rows not handled as expected."""
        return self.planted - self.as_expected


@dataclass(frozen=True)
class BlindSpotResult:
    """A known blind spot: planted cases and the observed outcomes, never graded (SPEC 23)."""

    case_type: str
    planted: int
    observed: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class PrivacyResult:
    """Raw values found where none may be (SPEC 20.4): traffic to the doubles, service logs, alerts."""

    traffic_hits: int
    log_hits: int
    identity_leaks: int
    values_searched: int
    files_scanned: int


@dataclass(frozen=True)
class Gate:
    """One gate of SPEC 20.4 and whether it passed."""

    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class Scorecard:
    """The measured result of one replayed data set."""

    profile: str
    seed: int
    tape_rows: int
    tapes: int
    banks: int
    fraud: tuple[CaseTypeResult, ...]
    honest: tuple[CaseTypeResult, ...]
    blind_spots: tuple[BlindSpotResult, ...]
    quality: tuple[QualityResult, ...]
    unexpected_fixes: int
    baseline_rows: int
    false_alarms: Mapping[str, int]
    false_holds: Mapping[str, int]
    other_rows: int
    race_wins: Mapping[str, int]
    privacy: PrivacyResult
    gates: tuple[Gate, ...]

    @property
    def passed(self) -> bool:
        """Every gate passed."""
        return all(gate.passed for gate in self.gates)

    @property
    def gates_passed(self) -> int:
        """How many gates passed."""
        return sum(1 for gate in self.gates if gate.passed)

    @property
    def total_false_alarms(self) -> int:
        """False alarms over every group."""
        return sum(self.false_alarms.values())

    @property
    def total_false_holds(self) -> int:
        """False holds over every group."""
        return sum(self.false_holds.values())
