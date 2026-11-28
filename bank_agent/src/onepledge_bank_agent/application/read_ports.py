"""The read ports of the API and the command line (SPEC 8.6 read side, 17.3, 18).

`ReadModel` builds the views of `read_models.py` in the orders the contract states, each total
(ties broken by id). `AuditLog` reads the hash chained audit log; appends go through
`UnitOfWork.record`, so the chain is written in one place. Both are reached through a `ReadSession`,
one read-only transaction on one snapshot, so a page and its counts agree; a use case that audits
a read writes the entry through a unit of work. Every list reads each row inside its own guard: a row
the store holds but cannot turn into a view is left out of its page and counted in the log, and
the rest of the page is still served (SPEC_DECISIONS 100.3, 142).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Collection
from types import TracebackType
from typing import Protocol, Self

from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    AuditFilter,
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
from onepledge_bank_agent.domain.audit import AuditEntry
from onepledge_bank_agent.domain.enums import RowDisposition


class ReadModel(Protocol):
    """The views of one bank's records, read for a person or the command line."""

    def facilities(self, window: Window) -> Page[FacilityView]:
        """Facilities ordered by name, then id."""
        ...

    def tapes(self, where: TapeFilter, window: Window) -> Page[TapeView]:
        """Submissions ordered by upload time, newest first, then id."""
        ...

    def tape(self, submission_id: uuid.UUID) -> TapeView | None:
        """One submission."""
        ...

    def tape_items(
        self, submission_id: uuid.UUID, disposition: RowDisposition | None, window: Window
    ) -> Page[TapeItemView]:
        """A submission's rows ordered by row number, optionally of one disposition."""
        ...

    def loans(self, where: LoanFilter, window: Window) -> Page[LoanView]:
        """Loans ordered by update time, newest first, then id."""
        ...

    def search_loans(self, search: LoanSearch, limit: int) -> Page[LoanView]:
        """Loans with this VIN and, or, this lender loan number, newest first, at most `limit`."""
        ...

    def loan(self, loan_id: uuid.UUID) -> LoanView | None:
        """One loan."""
        ...

    def lineage(self, loan_id: uuid.UUID) -> LineageView | None:
        """A loan's steps (oldest first), tokens and alerts; the audit entries come from `AuditLog.about`."""
        ...

    def alerts(self, where: AlertFilter, window: Window) -> Page[Alert]:
        """Alerts ordered by receipt, newest first, then id."""
        ...

    def alert(self, alert_id: uuid.UUID) -> Alert | None:
        """One alert."""
        ...

    def certificates(self, where: CertificateFilter, window: Window) -> Page[CertificateView]:
        """Every stored certificate row (failed ones kept) ordered by receipt, newest first, then row id."""
        ...

    def certificate(self, certificate_id: uuid.UUID) -> CertificateView | None:
        """The row of a certificate id: the verified one when there is one, else the latest received."""
        ...


class AuditLog(Protocol):
    """Reads of `audit_log` for people: pages and the entries about given objects."""

    def page(self, where: AuditFilter, window: Window) -> Page[AuditEntry]:
        """Entries with seq above `after_seq` that match the filters, in seq order."""
        ...

    def about(self, object_ids: Collection[uuid.UUID], limit: int) -> tuple[AuditEntry, ...]:
        """The oldest `limit` entries whose object is one of these ids, in seq order."""
        ...


class ReadSession(Protocol):
    """One read-only transaction on one snapshot of the bank's records."""

    @property
    def records(self) -> ReadModel:
        """The views."""
        ...

    @property
    def audit(self) -> AuditLog:
        """The audit log."""
        ...

    def __enter__(self) -> Self:
        """Open the snapshot."""
        ...

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        """Close it; nothing was written."""
        ...


type ReadSessionFactory = Callable[[], ReadSession]
