"""`SqlRecordReads` and `SqlAuditPages`: alerts, certificates and the audit log, as people read them."""

from __future__ import annotations

import uuid
from collections.abc import Collection

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    AuditFilter,
    CertificateFilter,
    CertificateView,
    Page,
    Window,
)
from onepledge_bank_agent.domain.alert import Alert
from onepledge_bank_agent.domain.audit import AuditEntry
from onepledge_bank_agent.infrastructure.db.models import (
    AlertRow,
    AuditLogRow,
    CertificateRow,
    RegistryRequestRow,
)
from onepledge_bank_agent.infrastructure.db.repositories.alerts import alert_from_row
from onepledge_bank_agent.infrastructure.db.repositories.audit_log import audit_entry_from_row
from onepledge_bank_agent.infrastructure.db.repositories.certificates import certificate_from_row
from onepledge_bank_agent.infrastructure.db.repositories.read_rows import RowGuard


def _certificate_view(row: tuple[CertificateRow, uuid.UUID]) -> CertificateView:
    return CertificateView.of(certificate_from_row(row[0]), row[1])


class SqlRecordReads:
    """Alerts and certificates."""

    def __init__(self, session: Session, guard: RowGuard) -> None:
        self._session = session
        self._guard = guard

    def alerts(self, where: AlertFilter, window: Window) -> Page[Alert]:
        """Alerts by receipt, newest first, then id."""
        conditions: list[ColumnElement[bool]] = []
        if where.status is not None:
            conditions.append(AlertRow.status == where.status.value)
        if where.match_kind is not None:
            conditions.append(AlertRow.match_kind == where.match_kind.value)
        if where.loan_id is not None:
            conditions.append(AlertRow.loan_id == where.loan_id)
        total = self._session.execute(
            select(func.count()).select_from(AlertRow).where(*conditions)
        ).scalar_one()
        statement = (
            select(AlertRow)
            .where(*conditions)
            .order_by(AlertRow.received_at.desc(), AlertRow.alert_id)
            .limit(window.limit)
            .offset(window.offset)
        )
        alerts = self._guard.convert(self._session.execute(statement).scalars(), alert_from_row, "alerts")
        return Page(alerts, total, window)

    def alert(self, alert_id: uuid.UUID) -> Alert | None:
        """One alert."""
        rows = self._session.execute(select(AlertRow).where(AlertRow.alert_id == alert_id)).scalars()
        found = self._guard.convert(rows, alert_from_row, "alerts")
        return found[0] if found else None

    def certificates(self, where: CertificateFilter, window: Window) -> Page[CertificateView]:
        """Every stored certificate row by receipt, newest first, then row id."""
        conditions: list[ColumnElement[bool]] = []
        if where.submission_id is not None:
            conditions.append(RegistryRequestRow.submission_id == where.submission_id)
        if where.verified is not None:
            conditions.append(CertificateRow.verified.is_(where.verified))
        joined = select(CertificateRow, RegistryRequestRow.submission_id).join(
            RegistryRequestRow, RegistryRequestRow.request_id == CertificateRow.request_id
        )
        total = self._session.execute(
            select(func.count())
            .select_from(CertificateRow)
            .join(RegistryRequestRow, RegistryRequestRow.request_id == CertificateRow.request_id)
            .where(*conditions)
        ).scalar_one()
        statement = (
            joined.where(*conditions)
            .order_by(CertificateRow.received_at.desc(), CertificateRow.certificate_row_id)
            .limit(window.limit)
            .offset(window.offset)
        )
        rows = self._session.execute(statement).all()
        return Page(self._guard.convert(rows, _certificate_view, "certificates"), total, window)

    def certificate(self, certificate_id: uuid.UUID) -> CertificateView | None:
        """The verified row of the certificate, else the latest received."""
        statement = (
            select(CertificateRow, RegistryRequestRow.submission_id)
            .join(RegistryRequestRow, RegistryRequestRow.request_id == CertificateRow.request_id)
            .where(CertificateRow.certificate_id == certificate_id)
            .order_by(
                CertificateRow.verified.desc(),
                CertificateRow.received_at.desc(),
                CertificateRow.certificate_row_id,
            )
            .limit(1)
        )
        rows = self._guard.convert(self._session.execute(statement).all(), _certificate_view, "certificates")
        return rows[0] if rows else None


class SqlAuditPages:
    """The `AuditLog` port: pages of the audit log and the entries about given objects."""

    def __init__(self, session: Session, guard: RowGuard) -> None:
        self._session = session
        self._guard = guard

    def page(self, where: AuditFilter, window: Window) -> Page[AuditEntry]:
        """Entries above `after_seq` matching the filters, in seq order."""
        conditions: list[ColumnElement[bool]] = [AuditLogRow.seq > where.after_seq]
        if where.action is not None:
            conditions.append(AuditLogRow.action == where.action)
        if where.object_type is not None:
            conditions.append(AuditLogRow.object_type == where.object_type)
        if where.object_id is not None:
            conditions.append(AuditLogRow.object_id == where.object_id)
        if where.actor_user_id is not None:
            conditions.append(AuditLogRow.actor_user_id == where.actor_user_id)
        total = self._session.execute(
            select(func.count()).select_from(AuditLogRow).where(*conditions)
        ).scalar_one()
        statement = (
            select(AuditLogRow)
            .where(*conditions)
            .order_by(AuditLogRow.seq)
            .limit(window.limit)
            .offset(window.offset)
        )
        entries = self._guard.convert(
            self._session.execute(statement).scalars(), audit_entry_from_row, "audit_log"
        )
        return Page(entries, total, window)

    def about(self, object_ids: Collection[uuid.UUID], limit: int) -> tuple[AuditEntry, ...]:
        """The oldest `limit` entries about these objects, in seq order."""
        statement = (
            select(AuditLogRow)
            .where(AuditLogRow.object_id.in_(sorted(object_ids)))
            .order_by(AuditLogRow.seq)
            .limit(limit)
        )
        return self._guard.convert(
            self._session.execute(statement).scalars(), audit_entry_from_row, "audit_log"
        )
