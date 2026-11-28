"""`SqlLoanReads`: loans, the loan search and the lineage of one loan (SPEC 17.3)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.orm import Session

from onepledge_bank_agent.application.read_models import (
    CertificateView,
    LineageStep,
    LineageView,
    LoanFilter,
    LoanSearch,
    LoanView,
    Page,
    RawRowView,
    RequestView,
    TapeRef,
    Window,
)
from onepledge_bank_agent.domain.enums import AlertStatus, RequestOrigin, RowDisposition, TapeKind
from onepledge_bank_agent.domain.loan import LoanRecord
from onepledge_bank_agent.infrastructure.db.models import (
    AlertRow,
    CertificateRow,
    CleaningIssueRow,
    LoanRow,
    LoanTokenRow,
    LocalCheckRow,
    RawRowRow,
    RegistryRequestItemRow,
    RegistryRequestRow,
    SubmissionItemRow,
    TapeSubmissionRow,
)
from onepledge_bank_agent.infrastructure.db.repositories.alerts import alert_from_row
from onepledge_bank_agent.infrastructure.db.repositories.certificates import certificate_from_row
from onepledge_bank_agent.infrastructure.db.repositories.mapping import loan_from_row
from onepledge_bank_agent.infrastructure.db.repositories.read_rows import (
    RowGuard,
    check_view,
    checks_in_order,
    issue_key,
    issue_view,
    outcome_view,
    token_view,
    tokens_in_order,
)

OPEN_STATUSES = (AlertStatus.NEW.value, AlertStatus.REVIEWING.value)


def _record(row: LoanRow) -> LoanRecord:
    return loan_from_row(row).record


class SqlLoanReads:
    """Loans and their lineage."""

    def __init__(self, session: Session, guard: RowGuard) -> None:
        self._session = session
        self._guard = guard

    def _page(
        self, conditions: Sequence[ColumnElement[bool]], limit: int, offset: int
    ) -> tuple[LoanView, ...]:
        statement = (
            select(LoanRow)
            .where(*conditions)
            .order_by(LoanRow.updated_at.desc(), LoanRow.loan_id)
            .limit(limit)
            .offset(offset)
        )
        records = self._guard.convert(self._session.execute(statement).scalars(), _record, "loans")
        counts = dict(
            self._session.execute(
                select(AlertRow.loan_id, func.count())
                .where(AlertRow.loan_id.in_([r.loan_id for r in records]), AlertRow.status.in_(OPEN_STATUSES))
                .group_by(AlertRow.loan_id)
            ).all()
        )
        return tuple(LoanView(record, counts.get(record.loan_id, 0)) for record in records)

    def _total(self, conditions: Sequence[ColumnElement[bool]]) -> int:
        total: int = self._session.execute(
            select(func.count()).select_from(LoanRow).where(*conditions)
        ).scalar_one()
        return total

    def loans(self, where: LoanFilter, window: Window) -> Page[LoanView]:
        """Loans by update time, newest first, then id."""
        conditions: list[ColumnElement[bool]] = []
        if where.facility_id is not None:
            conditions.append(LoanRow.facility_id == where.facility_id)
        if where.state is not None:
            conditions.append(LoanRow.state == where.state.value)
        if where.submission_id is not None:
            conditions.append(
                exists().where(
                    SubmissionItemRow.loan_id == LoanRow.loan_id,
                    SubmissionItemRow.submission_id == where.submission_id,
                )
            )
        return Page(self._page(conditions, window.limit, window.offset), self._total(conditions), window)

    def search_loans(self, search: LoanSearch, limit: int) -> Page[LoanView]:
        """Exact matches on the VIN and, or, the lender loan number."""
        conditions: list[ColumnElement[bool]] = []
        if search.vin is not None:
            conditions.append(LoanRow.vin == search.vin)
        if search.lender_loan_number is not None:
            conditions.append(LoanRow.lender_loan_number == search.lender_loan_number)
        return Page(self._page(conditions, limit, 0), self._total(conditions), Window(limit, 0))

    def loan(self, loan_id: uuid.UUID) -> LoanView | None:
        """One loan."""
        views = self._page([LoanRow.loan_id == loan_id], 1, 0)
        return views[0] if views else None

    def lineage(self, loan_id: uuid.UUID) -> LineageView | None:
        """The loan, a step per tape it appeared on (oldest first), its codes and its alerts."""
        loan = self.loan(loan_id)
        if loan is None:
            return None
        steps = _Steps(self._session, self._guard, loan_id)
        tokens = self._session.execute(select(LoanTokenRow).where(LoanTokenRow.loan_id == loan_id)).scalars()
        alerts = self._session.execute(
            select(AlertRow)
            .where(AlertRow.loan_id == loan_id)
            .order_by(AlertRow.received_at, AlertRow.alert_id)
        ).scalars()
        return LineageView(
            loan=loan,
            steps=steps.all(),
            tokens=tokens_in_order(self._guard.convert(tokens, token_view, "loan_tokens")),
            alerts=self._guard.convert(alerts, alert_from_row, "alerts"),
        )


class _Steps:
    """The lineage steps of one loan."""

    def __init__(self, session: Session, guard: RowGuard, loan_id: uuid.UUID) -> None:
        self._session = session
        self._guard = guard
        self._loan_id = loan_id

    def all(self) -> tuple[LineageStep, ...]:
        """Every tape the loan appeared on, by upload time then id."""
        statement = (
            select(SubmissionItemRow, TapeSubmissionRow, RawRowRow)
            .join(TapeSubmissionRow, TapeSubmissionRow.submission_id == SubmissionItemRow.submission_id)
            .join(RawRowRow, RawRowRow.raw_id == SubmissionItemRow.raw_id)
            .where(SubmissionItemRow.loan_id == self._loan_id)
            .order_by(TapeSubmissionRow.uploaded_at, TapeSubmissionRow.submission_id)
        )
        rows = self._session.execute(statement).all()
        return self._guard.convert(rows, self._step, "submission_items")

    def _step(self, row: tuple[SubmissionItemRow, TapeSubmissionRow, RawRowRow]) -> LineageStep:
        item, tape, raw = row
        issues = self._session.execute(
            select(CleaningIssueRow).where(CleaningIssueRow.raw_id == item.raw_id)
        ).scalars()
        checks = self._session.execute(
            select(LocalCheckRow).where(
                LocalCheckRow.submission_id == tape.submission_id, LocalCheckRow.loan_id == self._loan_id
            )
        ).scalars()
        request = self._request(tape.submission_id)
        return LineageStep(
            tape=TapeRef(
                tape.submission_id, TapeKind(tape.kind), tape.file_name, tape.file_sha256, tape.as_of_date
            ),
            disposition=RowDisposition(item.disposition),
            raw_row=RawRowView(
                raw.raw_id,
                raw.row_number,
                dict(raw.raw_payload),
                tuple(raw.raw_cells),
                raw.raw_text,
                raw.row_sha256,
                raw.received_at,
            ),
            cleaning_issues=tuple(sorted((issue_view(i) for i in issues), key=issue_key)),
            checks=checks_in_order(check_view(check) for check in checks),
            registry_request=request,
            certificate=self._certificate(request, tape.submission_id) if request is not None else None,
        )

    def _request(self, submission_id: uuid.UUID) -> RequestView | None:
        """The latest request of this submission that carried the loan: a resubmission over the tape's
        own request, then one not sent yet, then the latest sent."""
        statement = (
            select(RegistryRequestRow, RegistryRequestItemRow)
            .join(RegistryRequestItemRow, RegistryRequestItemRow.request_id == RegistryRequestRow.request_id)
            .where(
                RegistryRequestRow.submission_id == submission_id,
                RegistryRequestItemRow.loan_id == self._loan_id,
            )
            .order_by(
                RegistryRequestRow.origin,  # RESUBMIT sorts before TAPE in code point order
                RegistryRequestRow.sent_at.desc(),  # PostgreSQL puts the unsent (newest) first
                RegistryRequestRow.request_id,
            )
            .limit(1)
        )
        found = self._session.execute(statement).first()
        if found is None:
            return None
        request, item = found
        return RequestView(
            request_id=request.request_id,
            kind=TapeKind(request.kind),
            origin=RequestOrigin(request.origin),
            idempotency_key=request.idempotency_key,
            item_count=request.item_count,
            attempts=request.attempts,
            sent_at=request.sent_at,
            response_status=request.response_status,
            outcome=outcome_view(item, request.certificate_id),
        )

    def _certificate(self, request: RequestView, submission_id: uuid.UUID) -> CertificateView | None:
        """The verified certificate of the request, else the latest row received for it."""
        statement = (
            select(CertificateRow)
            .where(CertificateRow.request_id == request.request_id)
            .order_by(
                CertificateRow.verified.desc(),
                CertificateRow.received_at.desc(),
                CertificateRow.certificate_row_id,
            )
            .limit(1)
        )
        rows = self._guard.convert(
            self._session.execute(statement).scalars(),
            lambda row: CertificateView.of(certificate_from_row(row), submission_id),
            "certificates",
        )
        return rows[0] if rows else None
