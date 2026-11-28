"""`GetLoanLineage` and `ListAuditLog`: the two most sensitive views, audited when read (SPEC 17.2).

Each reads in one read session, then writes `LINEAGE_VIEWED` or `AUDIT_LOG_VIEWED` with the
requester (a user, or the system actor with `via` cli on the command line, SPEC 19) before the view
is returned, so no view leaves without its entry. The lineage carries the audit entries about the
loan, its alerts and its submissions, oldest first, at most 200 (SPEC 17.3).
"""

from __future__ import annotations

import uuid
from dataclasses import replace

from onepledge_bank_agent.application.ports import UnitOfWorkFactory
from onepledge_bank_agent.application.read_models import (
    LINEAGE_AUDIT_LIMIT,
    AuditFilter,
    LineageView,
    Page,
    Window,
)
from onepledge_bank_agent.application.read_ports import ReadSessionFactory
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.domain.audit import AuditDraft, AuditEntry
from onepledge_bank_agent.domain.canonical_json import JsonValue
from onepledge_bank_agent.domain.enums import AuditAction, AuditObjectType, AuditOutcome
from onepledge_bank_agent.domain.errors import NotFoundError


class _AuditedRead:
    """A read whose viewing is recorded."""

    def __init__(self, reads: ReadSessionFactory, units: UnitOfWorkFactory) -> None:
        self._reads = reads
        self._units = units

    def _record(self, draft: AuditDraft) -> None:
        with self._units() as unit:
            unit.record(draft)
            unit.commit()


class GetLoanLineage(_AuditedRead):
    """Everything one loan's current state rests on."""

    def execute(self, loan_id: uuid.UUID, requester: Requester) -> LineageView:
        """The lineage, or `NotFoundError`; the read is audited as `LINEAGE_VIEWED`."""
        with self._reads() as session:
            found = session.records.lineage(loan_id)
            if found is None:
                raise NotFoundError
            objects = {
                loan_id,
                *(alert.record.alert_id for alert in found.alerts),
                *(step.tape.submission_id for step in found.steps),
            }
            entries = session.audit.about(objects, LINEAGE_AUDIT_LIMIT)
        self._record(
            AuditDraft(
                AuditAction.LINEAGE_VIEWED,
                requester.actor,
                AuditObjectType.LOAN,
                loan_id,
                AuditOutcome.SUCCESS,
                requester.detail(),
                requester.request_id,
            )
        )
        return replace(found, audit=entries)


class ListAuditLog(_AuditedRead):
    """Pages of the hash chained audit log, in seq order."""

    def execute(self, where: AuditFilter, window: Window, requester: Requester) -> Page[AuditEntry]:
        """The page; the read is audited as `AUDIT_LOG_VIEWED` with the names of its filters and the
        number of entries returned, never a filter's value."""
        with self._reads() as session:
            page = session.audit.page(where, window)
        filters: list[JsonValue] = [name for name in where.given() if name != "after_seq"]
        detail: dict[str, JsonValue] = {
            "after_seq": where.after_seq,
            "filters": filters,
            "limit": window.limit,
            "offset": window.offset,
            "count": len(page.items),
            **requester.detail(),
        }
        self._record(
            AuditDraft(
                AuditAction.AUDIT_LOG_VIEWED,
                requester.actor,
                AuditObjectType.AUDIT_LOG,
                None,
                AuditOutcome.SUCCESS,
                detail,
                requester.request_id,
            )
        )
        return page
