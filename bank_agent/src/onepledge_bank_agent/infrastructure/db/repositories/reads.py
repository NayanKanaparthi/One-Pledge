"""`SqlReadModel`: the `ReadModel` port over one session, made of the tape, loan and record reads."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from onepledge_bank_agent.application.ports import OperationalLog
from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    CertificateFilter,
    CertificateView,
    FacilityView,
    LineageView,
    LoanFilter,
    LoanSearch,
    LoanView,
    Page,
    TapeFilter,
    TapeItemView,
    TapeView,
    Window,
)
from onepledge_bank_agent.domain.alert import Alert
from onepledge_bank_agent.domain.enums import RowDisposition
from onepledge_bank_agent.infrastructure.db.repositories.read_rows import RowGuard
from onepledge_bank_agent.infrastructure.db.repositories.reads_loans import SqlLoanReads
from onepledge_bank_agent.infrastructure.db.repositories.reads_records import SqlRecordReads
from onepledge_bank_agent.infrastructure.db.repositories.reads_tapes import SqlTapeReads


class SqlReadModel:
    """Every view of the API and the command line, read in the caller's transaction."""

    def __init__(self, session: Session, log: OperationalLog) -> None:
        guard = RowGuard(log)
        self._tapes = SqlTapeReads(session, guard)
        self._loans = SqlLoanReads(session, guard)
        self._records = SqlRecordReads(session, guard)

    def facilities(self, window: Window) -> Page[FacilityView]:
        """Facilities by name."""
        return self._tapes.facilities(window)

    def tapes(self, where: TapeFilter, window: Window) -> Page[TapeView]:
        """Submissions, newest first."""
        return self._tapes.tapes(where, window)

    def tape(self, submission_id: uuid.UUID) -> TapeView | None:
        """One submission."""
        return self._tapes.tape(submission_id)

    def tape_items(
        self, submission_id: uuid.UUID, disposition: RowDisposition | None, window: Window
    ) -> Page[TapeItemView]:
        """A submission's rows."""
        return self._tapes.tape_items(submission_id, disposition, window)

    def loans(self, where: LoanFilter, window: Window) -> Page[LoanView]:
        """Loans, most recently changed first."""
        return self._loans.loans(where, window)

    def search_loans(self, search: LoanSearch, limit: int) -> Page[LoanView]:
        """Loans by VIN or lender loan number."""
        return self._loans.search_loans(search, limit)

    def loan(self, loan_id: uuid.UUID) -> LoanView | None:
        """One loan."""
        return self._loans.loan(loan_id)

    def lineage(self, loan_id: uuid.UUID) -> LineageView | None:
        """A loan's lineage without its audit entries."""
        return self._loans.lineage(loan_id)

    def alerts(self, where: AlertFilter, window: Window) -> Page[Alert]:
        """Alerts, newest first."""
        return self._records.alerts(where, window)

    def alert(self, alert_id: uuid.UUID) -> Alert | None:
        """One alert."""
        return self._records.alert(alert_id)

    def certificates(self, where: CertificateFilter, window: Window) -> Page[CertificateView]:
        """Certificate rows, newest first."""
        return self._records.certificates(where, window)

    def certificate(self, certificate_id: uuid.UUID) -> CertificateView | None:
        """One certificate."""
        return self._records.certificate(certificate_id)
