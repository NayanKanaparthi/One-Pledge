"""The read side of SPEC 8.6: `ListFacilities`, `ListTapes`, `GetTape`, `ListTapeItems`, `ListLoans`,
`SearchLoans`, `GetLoan`, `ListAlerts`, `GetAlert`, `ListCertificates`, `GetCertificate`.

Each reads inside one read-only transaction on one snapshot and returns views. Who may read is
decided before, by `AccessPolicy` at the interface (SPEC 18.1). An id of the right shape that names nothing is
`NotFoundError`. A loan search carries its values in the command only: nothing about it is logged.
"""

from __future__ import annotations

import uuid

from onepledge_bank_agent.application.read_models import (
    SEARCH_LIMIT,
    AlertFilter,
    CertificateFilter,
    CertificateView,
    FacilityView,
    LoanFilter,
    LoanSearch,
    LoanView,
    Page,
    TapeFilter,
    TapeItemView,
    TapeView,
    Window,
)
from onepledge_bank_agent.application.read_ports import ReadSessionFactory
from onepledge_bank_agent.domain.alert import Alert
from onepledge_bank_agent.domain.enums import RowDisposition
from onepledge_bank_agent.domain.errors import NotFoundError


class _Reader:
    """A use case that only reads."""

    def __init__(self, reads: ReadSessionFactory) -> None:
        self._reads = reads


class ListFacilities(_Reader):
    """The credit lines of this bank with loan counts by state."""

    def execute(self, window: Window) -> Page[FacilityView]:
        """A page ordered by name."""
        with self._reads() as session:
            return session.records.facilities(window)


class ListTapes(_Reader):
    """Tape submissions, newest first."""

    def execute(self, where: TapeFilter, window: Window) -> Page[TapeView]:
        """A page of the matching submissions."""
        with self._reads() as session:
            return session.records.tapes(where, window)


class GetTape(_Reader):
    """One submission with its counts and stage history."""

    def execute(self, submission_id: uuid.UUID) -> TapeView:
        """The submission, or `NotFoundError`."""
        with self._reads() as session:
            found = session.records.tape(submission_id)
        if found is None:
            raise NotFoundError
        return found


class ListTapeItems(_Reader):
    """The outcome of every row of one submission (the review list included)."""

    def execute(
        self, submission_id: uuid.UUID, disposition: RowDisposition | None, window: Window
    ) -> Page[TapeItemView]:
        """A page of rows by row number; `NotFoundError` for an unknown submission."""
        with self._reads() as session:
            if session.records.tape(submission_id) is None:
                raise NotFoundError
            return session.records.tape_items(submission_id, disposition, window)


class ListLoans(_Reader):
    """This bank's loans, most recently changed first."""

    def execute(self, where: LoanFilter, window: Window) -> Page[LoanView]:
        """A page of the matching loans."""
        with self._reads() as session:
            return session.records.loans(where, window)


class SearchLoans(_Reader):
    """Loans by VIN or lender loan number; the values travel in the request body only."""

    def execute(self, search: LoanSearch) -> Page[LoanView]:
        """At most 50 matches, newest first."""
        with self._reads() as session:
            return session.records.search_loans(search, SEARCH_LIMIT)


class GetLoan(_Reader):
    """One loan."""

    def execute(self, loan_id: uuid.UUID) -> LoanView:
        """The loan, or `NotFoundError`."""
        with self._reads() as session:
            found = session.records.loan(loan_id)
        if found is None:
            raise NotFoundError
        return found


class ListAlerts(_Reader):
    """Alerts on this bank's own loans, newest first."""

    def execute(self, where: AlertFilter, window: Window) -> Page[Alert]:
        """A page of the matching alerts."""
        with self._reads() as session:
            return session.records.alerts(where, window)


class GetAlert(_Reader):
    """One alert."""

    def execute(self, alert_id: uuid.UUID) -> Alert:
        """The alert, or `NotFoundError`."""
        with self._reads() as session:
            found = session.records.alert(alert_id)
        if found is None:
            raise NotFoundError
        return found


class ListCertificates(_Reader):
    """Every registry certificate this bank received, failed ones included."""

    def execute(self, where: CertificateFilter, window: Window) -> Page[CertificateView]:
        """A page, newest first."""
        with self._reads() as session:
            return session.records.certificates(where, window)


class GetCertificate(_Reader):
    """One certificate with its signed body."""

    def execute(self, certificate_id: uuid.UUID) -> CertificateView:
        """The verified row of the certificate when there is one, else the latest; or `NotFoundError`."""
        with self._reads() as session:
            found = session.records.certificate(certificate_id)
        if found is None:
            raise NotFoundError
        return found
