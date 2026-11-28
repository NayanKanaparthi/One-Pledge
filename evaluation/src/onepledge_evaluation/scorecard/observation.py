"""What the stack did with every tape row, observed through the bank APIs only (SPEC 20.4).

`ObservationCollector` finds each step's submission by the SHA-256 of its file in `GET /v1/tapes`,
reads every page of `GET /v1/tapes/{id}/items`, and every page of `GET /v1/alerts` at each bank, as
the demo analyst. Each row becomes an `ObservedRow`: disposition, cleaning issues, check results,
the registry item and the alerts on the row's loan. The databases are never read.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.errors import ServiceAnswerError
from onepledge_evaluation.replay.bank_api import Document
from onepledge_evaluation.replay.sessions import ANALYST, Sessions

REJECTED = "REJECTED"
HELD_LOCAL = "HELD_LOCAL"
OTHER = "OTHER"
REGISTRY_OUTCOMES = frozenset({"LOCKED", "CONFLICT", "RELEASED"})
FAIL = "FAIL"


def _names(value: object) -> frozenset[str]:
    if not isinstance(value, list):
        return frozenset()
    return frozenset(str(item) for item in value)


def _objects(value: object) -> list[dict[str, object]]:
    """The JSON objects of a list value; anything else gives none."""
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _optional(document: Mapping[str, object], key: str) -> str | None:
    value = document.get(key)
    return value if isinstance(value, str) else None


@dataclass(frozen=True)
class ObservedAlert:
    """One alert of a bank, as `GET /v1/alerts` shows it."""

    alert_id: str
    case_id: str
    role: str
    match_kind: str
    match_basis: str
    status: str
    kinds_matched: frozenset[str]

    @classmethod
    def parse(cls, document: Document) -> ObservedAlert:
        """One alert object."""
        return cls(
            str(document.get("alert_id")),
            str(document.get("registry_case_id")),
            str(document.get("role")),
            str(document.get("match_kind")),
            str(document.get("match_basis")),
            str(document.get("status")),
            _names(document.get("kinds_matched")),
        )


@dataclass(frozen=True)
class ObservedRegistry:
    """The registry item of a row, when something about it left the bank."""

    result: str | None
    match_kind: str | None
    match_basis: str | None
    kinds_matched: frozenset[str]
    case_id: str | None


@dataclass(frozen=True)
class ObservedRow:
    """One tape row as the bank agent reports it."""

    step_id: str
    bank_code: str
    row_number: int
    disposition: str
    loan_id: str | None
    issues: tuple[tuple[str, str], ...]
    checks: Mapping[str, tuple[str, str]]
    registry: ObservedRegistry | None
    alerts: tuple[ObservedAlert, ...] = field(default=())

    @property
    def outcome(self) -> str:
        """REJECTED, HELD_LOCAL, the registry result (LOCKED, CONFLICT, RELEASED), or OTHER (SPEC 20.4)."""
        if self.disposition == REJECTED:
            return REJECTED
        if self.registry is not None and self.registry.result in REGISTRY_OUTCOMES:
            return str(self.registry.result)
        if self.registry is None and self.failed_checks:
            return HELD_LOCAL
        return OTHER

    @property
    def failed_checks(self) -> frozenset[str]:
        """The check types whose result is FAIL."""
        return frozenset(kind for kind, (result, _) in self.checks.items() if result == FAIL)

    def problems(self, action: str | None = None) -> frozenset[str]:
        """The cleaning problems of the row, of one action when given."""
        return frozenset(problem for problem, act in self.issues if action is None or act == action)

    def summary(self) -> str:
        """A short description of what was observed, for the list of missed cases (codes only)."""
        parts = [self.outcome]
        if self.registry is not None and self.registry.match_kind:
            parts.append(f"{self.registry.match_kind} {self.registry.match_basis}")
        if self.failed_checks:
            parts.append("failed " + ", ".join(sorted(self.failed_checks)))
        if self.outcome == REJECTED:
            parts.append(", ".join(sorted(self.problems())))
        parts.append(f"{len(self.alerts)} alerts" if len(self.alerts) != 1 else "1 alert")
        return "; ".join(parts)


def parse_item(step_id: str, bank_code: str, item: Document) -> ObservedRow:
    """One `TapeItem` of the contract as an observed row (alerts are attached later)."""
    issues = tuple(
        (str(issue.get("problem")), str(issue.get("action"))) for issue in _objects(item.get("issues"))
    )
    checks = {
        str(check.get("check_type")): (str(check.get("result")), str(check.get("reason_code")))
        for check in _objects(item.get("checks"))
    }
    registry_document = item.get("registry")
    registry = None
    if isinstance(registry_document, dict):
        registry = ObservedRegistry(
            _optional(registry_document, "result"),
            _optional(registry_document, "match_kind"),
            _optional(registry_document, "match_basis"),
            _names(registry_document.get("kinds_matched")),
            _optional(registry_document, "registry_case_id"),
        )
    number = item.get("row_number")
    if not isinstance(number, int):
        raise ServiceAnswerError(f"Bank agent {bank_code} answered a tape item without a row number.")
    return ObservedRow(
        step_id,
        bank_code,
        number,
        str(item.get("disposition")),
        _optional(item, "loan_id"),
        issues,
        checks,
        registry,
    )


@dataclass(frozen=True)
class Observations:
    """Every observed row by (step id, row number), and every alert object by bank."""

    rows: Mapping[tuple[str, int], ObservedRow]
    alerts: Mapping[str, tuple[Document, ...]]
    submissions: Mapping[str, str]

    def row(self, step_id: str, row_number: int) -> ObservedRow | None:
        """The observed row, or None when the bank reported no such row."""
        return self.rows.get((step_id, row_number))


class ObservationCollector:
    """Reads the outcome of every step of a replayed data set through the bank APIs."""

    def __init__(self, data: DataSet, sessions: Sessions) -> None:
        self._data = data
        self._sessions = sessions

    def collect(self) -> Observations:
        """Every row of every step and every alert of every bank."""
        manifest = self._data.manifest()
        banks = sorted({step.bank_code for step in manifest.steps})
        alerts = {bank: tuple(self._client_alerts(bank)) for bank in banks}
        by_loan: dict[tuple[str, str], list[ObservedAlert]] = {}
        for bank, documents in alerts.items():
            for document in documents:
                by_loan.setdefault((bank, str(document.get("loan_id"))), []).append(
                    ObservedAlert.parse(document)
                )
        tapes = {bank: self._tapes_by_hash(bank) for bank in banks}
        rows: dict[tuple[str, int], ObservedRow] = {}
        submissions: dict[str, str] = {}
        for step in manifest.steps:
            digest = hashlib.sha256(self._data.read_bytes(step.file, "manifest.json")).hexdigest()
            submission_id = tapes[step.bank_code].get(digest)
            if submission_id is None:
                continue
            submissions[step.step_id] = submission_id
            token = self._sessions.token(step.bank_code, ANALYST)
            for item in self._sessions.client(step.bank_code).tape_items(token, submission_id):
                row = parse_item(step.step_id, step.bank_code, item)
                loan_alerts = (
                    tuple(by_loan.get((step.bank_code, str(row.loan_id)), ())) if row.loan_id else ()
                )
                rows[(step.step_id, row.row_number)] = replace(row, alerts=loan_alerts)
        return Observations(rows, alerts, submissions)

    def _client_alerts(self, bank: str) -> list[Document]:
        return self._sessions.client(bank).alerts(self._sessions.token(bank, ANALYST))

    def _tapes_by_hash(self, bank: str) -> dict[str, str]:
        tapes = self._sessions.client(bank).tapes(self._sessions.token(bank, ANALYST))
        return {str(tape.get("file_sha256")): str(tape.get("submission_id")) for tape in tapes}
