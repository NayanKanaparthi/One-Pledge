"""What the read side returns: pages and views of one bank's records (`bank_agent.yaml`, SPEC 17.3).

The views are plain data built by the read ports; the interface renders them as the contract's
documents and the command line as tables. A view carries the identifier of everything it names, so
each element can be looked up on its own.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime

from onepledge_bank_agent.domain.alert import Alert
from onepledge_bank_agent.domain.audit import AuditEntry
from onepledge_bank_agent.domain.canonical_json import JsonValue
from onepledge_bank_agent.domain.entities import Certificate, Facility, Lender
from onepledge_bank_agent.domain.enums import (
    AlertStatus,
    CheckOutcome,
    CheckReason,
    CheckType,
    CleaningAction,
    CleaningProblem,
    LoanState,
    MatchBasis,
    MatchKind,
    RegistryItemResult,
    RequestOrigin,
    RowDisposition,
    TapeKind,
    TapeStatus,
    TokenKind,
)
from onepledge_bank_agent.domain.errors import InvalidValueError
from onepledge_bank_agent.domain.loan import LoanRecord
from onepledge_bank_agent.domain.tape import TapeSubmission
from onepledge_bank_agent.domain.tape_views import StageMark, TapeCounts

DEFAULT_LIMIT = 50
MAX_LIMIT = 200
MAX_OFFSET = 1_000_000
SEARCH_LIMIT = 50
LINEAGE_AUDIT_LIMIT = 200


@dataclass(frozen=True)
class Window:
    """`limit` (1 to 200) and `offset` (0 to 1,000,000) of a page (SPEC 18.1, SPEC_DECISIONS 23 a)."""

    limit: int = DEFAULT_LIMIT
    offset: int = 0


@dataclass(frozen=True)
class Page[T]:
    """One page of a total order, and the number of matching records."""

    items: tuple[T, ...]
    total: int
    window: Window


@dataclass(frozen=True)
class FacilityView:
    """A facility, its lender, its loan counts by state and the balance it holds locked."""

    facility: Facility
    lender: Lender
    loan_counts: Mapping[LoanState, int]
    locked_balance_cents: int


@dataclass(frozen=True)
class TapeFilter:
    """The filters of `GET /v1/tapes`."""

    facility_id: uuid.UUID | None = None
    status: TapeStatus | None = None
    kind: TapeKind | None = None


@dataclass(frozen=True)
class TapeView:
    """A submission with its counts and its stage history."""

    tape: TapeSubmission
    counts: TapeCounts
    stage_history: tuple[StageMark, ...]


@dataclass(frozen=True)
class IssueView:
    """A cleaning issue with its id."""

    issue_id: uuid.UUID
    field: str
    problem: CleaningProblem
    action: CleaningAction


@dataclass(frozen=True)
class CheckView:
    """A local check result with its id, evidence and time."""

    check_id: uuid.UUID
    check_type: CheckType
    outcome: CheckOutcome
    reason: CheckReason
    evidence: Mapping[str, JsonValue]
    checked_at: datetime


@dataclass(frozen=True)
class ItemOutcomeView:
    """What the registry answered for one item (`RegistryItemOutcome`); `result` is None until answered."""

    request_id: uuid.UUID
    result: RegistryItemResult | None
    match_kind: MatchKind | None
    match_basis: MatchBasis | None
    kinds_matched: tuple[TokenKind, ...]
    registry_case_id: uuid.UUID | None
    certificate_id: uuid.UUID | None


@dataclass(frozen=True)
class TapeItemView:
    """The outcome of one row of a tape; `registry` is None when nothing about the row left the bank."""

    row_number: int
    raw_id: uuid.UUID
    disposition: RowDisposition
    loan_id: uuid.UUID | None
    loan_state: LoanState | None
    issues: tuple[IssueView, ...]
    checks: tuple[CheckView, ...]
    registry: ItemOutcomeView | None


@dataclass(frozen=True)
class LoanFilter:
    """The filters of `GET /v1/loans`; `submission_id` keeps the loans that appeared on that tape."""

    facility_id: uuid.UUID | None = None
    state: LoanState | None = None
    submission_id: uuid.UUID | None = None


@dataclass(frozen=True, repr=False)
class LoanSearch:
    """`POST /v1/loans/search`: a VIN, a lender loan number, or both. Never logged or audited."""

    vin: str | None = None
    lender_loan_number: str | None = None

    def __repr__(self) -> str:
        """The search names no value."""
        return "LoanSearch(***)"


@dataclass(frozen=True)
class LoanView:
    """A loan and the number of its alerts in NEW or REVIEWING."""

    record: LoanRecord
    open_alert_count: int


@dataclass(frozen=True)
class AlertFilter:
    """The filters of `GET /v1/alerts`."""

    status: AlertStatus | None = None
    match_kind: MatchKind | None = None
    loan_id: uuid.UUID | None = None


SUMMARY_KEYS = ("checked", "locked", "held", "released", "rejected")


@dataclass(frozen=True)
class CertificateView:
    """A stored certificate row, the bank's submission its request belongs to, and the summary its signed
    body states (`CertificateSummary`)."""

    certificate: Certificate
    submission_id: uuid.UUID
    summary: Mapping[str, int]

    @classmethod
    def of(cls, certificate: Certificate, submission_id: uuid.UUID) -> CertificateView:
        """The view; `InvalidValueError` when the stored body has no summary of five counts (a row the
        reader cannot show, left out of its page by the guard)."""
        summary = certificate.body.get("summary")
        if not isinstance(summary, dict) or set(summary) != set(SUMMARY_KEYS):
            raise InvalidValueError("summary", "INVALID_VALUE")
        counts: dict[str, int] = {}
        for key in SUMMARY_KEYS:
            value = summary[key]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise InvalidValueError("summary", "INVALID_VALUE")
            counts[key] = value
        return cls(certificate, submission_id, counts)


@dataclass(frozen=True)
class CertificateFilter:
    """The filters of `GET /v1/certificates`."""

    submission_id: uuid.UUID | None = None
    verified: bool | None = None


@dataclass(frozen=True)
class RawRowView:
    """A raw row exactly as the lender sent it."""

    raw_id: uuid.UUID
    row_number: int
    raw_payload: Mapping[str, str]
    raw_cells: tuple[str, ...]
    raw_text: str
    row_sha256: str
    received_at: datetime


@dataclass(frozen=True)
class RequestView:
    """The registry request that carried the loan, with the loan's own outcome."""

    request_id: uuid.UUID
    kind: TapeKind
    origin: RequestOrigin
    idempotency_key: str
    item_count: int
    attempts: int
    sent_at: datetime | None
    response_status: int | None
    outcome: ItemOutcomeView


@dataclass(frozen=True)
class TapeRef:
    """The facts of a tape a lineage step names."""

    submission_id: uuid.UUID
    kind: TapeKind
    file_name: str
    file_sha256: str
    as_of_date: date


@dataclass(frozen=True)
class LineageStep:
    """One tape the loan appeared on and everything it recorded about the loan."""

    tape: TapeRef
    disposition: RowDisposition
    raw_row: RawRowView
    cleaning_issues: tuple[IssueView, ...]
    checks: tuple[CheckView, ...]
    registry_request: RequestView | None
    certificate: CertificateView | None


@dataclass(frozen=True)
class TokenView:
    """One stored code of the loan: kind, code, key version and when it was stored. Never the input."""

    kind: TokenKind
    token: str
    key_version: str
    created_at: datetime


@dataclass(frozen=True)
class LineageView:
    """Everything a loan's current state rests on (`LoanLineage`, SPEC 17.3)."""

    loan: LoanView
    steps: tuple[LineageStep, ...]
    tokens: tuple[TokenView, ...]
    alerts: tuple[Alert, ...]
    audit: tuple[AuditEntry, ...] = field(default=())


@dataclass(frozen=True)
class AuditFilter:
    """The filters of `GET /v1/audit-log`; entries with `seq` above `after_seq`, in seq order."""

    after_seq: int = 0
    action: str | None = None
    object_type: str | None = None
    object_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None

    def given(self) -> tuple[str, ...]:
        """The names of the filters set, never their values (what `AUDIT_LOG_VIEWED` records)."""
        values = {
            "after_seq": self.after_seq or None,
            "action": self.action,
            "object_type": self.object_type,
            "object_id": self.object_id,
            "actor_user_id": self.actor_user_id,
        }
        return tuple(name for name, value in values.items() if value is not None)
