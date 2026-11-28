"""`AnswerKey`: the one class in the repository that opens `answer_key/answer_key.json` (SPEC 20.4).

It reads the key through the bounded JSON parser and turns every planted case, every data quality
row and the baseline expectation into typed objects, checking each field. Nothing else in the
repository reads the key; the bank agent and the doubles never see it (SPEC 5.3, 21.6).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from onepledge_evaluation.bounded_json import parse_bounded_json, require_object
from onepledge_evaluation.errors import DataSetError

KEY_FILE = Path("answer_key") / "answer_key.json"
_SOURCE = "answer_key/answer_key.json"
MAX_KEY_BYTES = 64 * 1024 * 1024
ACCEPTED, REJECTED = "ACCEPTED", "REJECTED"
LOCKED_OR_CONFLICT = "LOCKED_OR_CONFLICT"
FIXED = "FIXED"

type Json = dict[str, object]


def _text(document: Json, key: str) -> str:
    value = document.get(key)
    if not isinstance(value, str):
        raise DataSetError(f"{_SOURCE} has no text for {key}.")
    return value


def _optional(document: Json, key: str) -> str | None:
    value = document.get(key)
    if value is not None and not isinstance(value, str):
        raise DataSetError(f"{_SOURCE} has a value of the wrong type for {key}.")
    return value


def _names(document: Json, key: str) -> frozenset[str]:
    value = document.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise DataSetError(f"{_SOURCE} has no list of names for {key}.")
    return frozenset(str(item) for item in value)


def _objects(document: Json, key: str) -> list[Json]:
    value = document.get(key)
    if not isinstance(value, list):
        raise DataSetError(f"{_SOURCE} has no list for {key}.")
    return [require_object(item, _SOURCE) for item in value]


@dataclass(frozen=True)
class AlertExpectation:
    """The one alert a row's loan is expected to carry."""

    role: str
    match_kind: str


@dataclass(frozen=True)
class RowExpectation:
    """What one tape row is expected to become (SPEC 5.10, SPEC_DECISIONS 1 and 4)."""

    disposition: str
    cleaning_problems: frozenset[str]
    outcome: str
    failed_checks: frozenset[str]
    failed_check_reasons: Mapping[str, str]
    match_kind: str | None
    match_basis: str | None
    kinds_include: frozenset[str]
    kinds_exclude: frozenset[str]
    alert: AlertExpectation | None

    @classmethod
    def parse(cls, document: Json) -> RowExpectation:
        """One `expected` object of the key."""
        reasons = document.get("failed_check_reasons") or {}
        if not isinstance(reasons, dict) or not all(isinstance(v, str) for v in reasons.values()):
            raise DataSetError(f"{_SOURCE} has failed_check_reasons of the wrong form.")
        alert = document.get("alert")
        expected_alert = None
        if alert is not None:
            alert_object = require_object(alert, _SOURCE)
            expected_alert = AlertExpectation(_text(alert_object, "role"), _text(alert_object, "match_kind"))
        return cls(
            _text(document, "disposition"),
            _names(document, "cleaning_problems"),
            _text(document, "outcome"),
            _names(document, "failed_checks"),
            {str(k): str(v) for k, v in reasons.items()},
            _optional(document, "match_kind"),
            _optional(document, "match_basis"),
            _names(document, "kinds_matched_include"),
            _names(document, "kinds_matched_exclude"),
            expected_alert,
        )

    @property
    def expects_alarm(self) -> bool:
        """Whether the row is expected to conflict or to carry an alert (race rows always are)."""
        return self.outcome in {"CONFLICT", LOCKED_OR_CONFLICT} or self.alert is not None


@dataclass(frozen=True)
class RowRef:
    """A tape row: its step, bank and row number (data rows from 1, SPEC 5.10)."""

    step_id: str
    bank_code: str
    row_number: int


@dataclass(frozen=True)
class CaseRow:
    """One row of a planted case."""

    role: str
    ref: RowRef
    expected: RowExpectation


@dataclass(frozen=True)
class PlantedCase:
    """One planted case of the key."""

    case_id: str
    case_type: str
    category: str
    rows: tuple[CaseRow, ...]
    race_group: str | None


@dataclass(frozen=True)
class MessinessRow:
    """One data quality row of the key."""

    kind: str
    ref: RowRef
    expected_action: str
    expected_problem: str


def _ref(document: Json) -> RowRef:
    number = document.get("row_number")
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise DataSetError(f"{_SOURCE} has a row without a row number.")
    return RowRef(_text(document, "step_id"), _text(document, "bank_code"), number)


@dataclass(frozen=True)
class AnswerKey:
    """Every planted case, data quality row and inherent fix of one data set."""

    seed: int
    profile: str
    cases: tuple[PlantedCase, ...]
    messiness: tuple[MessinessRow, ...]
    inherent_fixes: Mapping[str, frozenset[str]]
    baseline: RowExpectation

    @classmethod
    def load(cls, data_dir: Path) -> AnswerKey:
        """Open and check the key of a data directory."""
        path = data_dir / KEY_FILE
        if not path.is_file():
            raise DataSetError(f"{_SOURCE} is missing from {data_dir}; run make data first.")
        if path.stat().st_size > MAX_KEY_BYTES:
            raise DataSetError(f"{_SOURCE} is larger than the harness reads.")
        document = require_object(parse_bounded_json(path.read_bytes(), _SOURCE), _SOURCE)
        return cls.parse(document)

    @classmethod
    def parse(cls, document: Json) -> AnswerKey:
        """The key from its JSON document."""
        seed = document.get("seed")
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise DataSetError(f"{_SOURCE} has no seed.")
        inherent = require_object(document.get("inherent_fixes", {}), _SOURCE)
        baseline = require_object(require_object(document.get("baseline"), _SOURCE).get("expected"), _SOURCE)
        baseline_expected = {"cleaning_problems": [], "failed_checks": [], "match_kind": None, **baseline}
        cases = tuple(
            PlantedCase(
                _text(case, "case_id"),
                _text(case, "case_type"),
                _text(case, "category"),
                tuple(
                    CaseRow(
                        _text(row, "role"),
                        _ref(row),
                        RowExpectation.parse(require_object(row.get("expected"), _SOURCE)),
                    )
                    for row in _objects(case, "rows")
                ),
                _optional(case, "race_group"),
            )
            for case in _objects(document, "cases")
        )
        messiness = tuple(
            MessinessRow(
                _text(row, "kind"), _ref(row), _text(row, "expected_action"), _text(row, "expected_problem")
            )
            for row in _objects(document, "messiness")
        )
        return cls(
            seed,
            _text(document, "profile"),
            cases,
            messiness,
            {str(code): _names(inherent, str(code)) for code in inherent},
            RowExpectation.parse(baseline_expected),
        )
