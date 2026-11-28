"""`MemoryReadModel` and `MemoryAuditPages`: the read ports of the memory unit of work.

They build the same views as `infrastructure/db/repositories/reads*.py`, in the same total orders
(UUIDs compared as their canonical text, which is the byte order PostgreSQL uses), with the counts
and stage history derived by the same domain functions. The port tests of
`tests/ports/test_read_ports.py` run against both and hold them to one behaviour.
"""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Callable, Collection, Iterable
from datetime import datetime
from typing import TYPE_CHECKING

from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    AuditFilter,
    CertificateFilter,
    CertificateView,
    CheckView,
    FacilityView,
    IssueView,
    ItemOutcomeView,
    LineageStep,
    LineageView,
    LoanFilter,
    LoanSearch,
    LoanView,
    Page,
    RawRowView,
    RequestView,
    TapeFilter,
    TapeItemView,
    TapeRef,
    TapeView,
    TokenView,
    Window,
)
from onepledge_bank_agent.domain.alert import Alert
from onepledge_bank_agent.domain.audit import AuditEntry
from onepledge_bank_agent.domain.entities import Certificate, RegistryRequest
from onepledge_bank_agent.domain.enums import (
    AlertStatus,
    AuditObjectType,
    CheckOutcome,
    CheckType,
    CleaningAction,
    LoanState,
    MatchBasis,
    MatchKind,
    RegistryItemResult,
    RequestOrigin,
    RowDisposition,
    TokenKind,
)
from onepledge_bank_agent.domain.tape import TapeSubmission
from onepledge_bank_agent.domain.tape_file import raw_payload
from onepledge_bank_agent.domain.tape_views import STAGE_ACTIONS, TapeCountFacts, stage_history

if TYPE_CHECKING:
    from bank_testkit.memory.stores import MemoryState
    from onepledge_bank_agent.application.ports import NewItem, StoredRawRow

OPEN = (AlertStatus.NEW, AlertStatus.REVIEWING)
CHECK_ORDER = {check_type: index for index, check_type in enumerate(CheckType)}
TOKEN_ORDER = {kind: index for index, kind in enumerate(TokenKind)}


def _newest_first[T](
    items: Iterable[T], at: Callable[[T], datetime], key: Callable[[T], uuid.UUID]
) -> list[T]:
    """By time descending, ties by id ascending (as `ORDER BY at DESC, id`)."""
    return sorted(sorted(items, key=lambda item: str(key(item))), key=at, reverse=True)


def _page[T](ordered: list[T], window: Window) -> Page[T]:
    return Page(tuple(ordered[window.offset : window.offset + window.limit]), len(ordered), window)


def _outcome_of(request: RegistryRequest, stored: tuple[object, ...] | None) -> ItemOutcomeView:
    """An item's answer as the memory store keeps it: `(result, already_held, kind, basis, kinds, case)`."""
    if stored is None:
        return ItemOutcomeView(request.request_id, None, None, None, (), None, None)
    result, _held, kind, basis, kinds, case_id = stored[:6]
    assert isinstance(result, RegistryItemResult) and isinstance(kinds, tuple)
    assert kind is None or isinstance(kind, MatchKind)
    assert basis is None or isinstance(basis, MatchBasis)
    assert case_id is None or isinstance(case_id, uuid.UUID)
    matched = tuple(TokenKind(k) for k in kinds)
    return ItemOutcomeView(request.request_id, result, kind, basis, matched, case_id, request.certificate_id)


class MemoryReadModel:
    """Every view, from the unit's copy of the state."""

    def __init__(self, state: MemoryState) -> None:
        self._state = state

    def facilities(self, window: Window) -> Page[FacilityView]:
        ordered = sorted(self._state.facilities.values(), key=lambda f: (f.name, str(f.facility_id)))
        views = []
        for facility in ordered[window.offset : window.offset + window.limit]:
            loans = [
                loan for loan in self._state.loans.values() if loan.record.facility_id == facility.facility_id
            ]
            counts = Counter(loan.state for loan in loans)
            locked = sum(
                loan.record.current_balance.cents for loan in loans if loan.state is LoanState.LOCKED
            )
            per_state = {state: counts.get(state, 0) for state in LoanState}
            views.append(FacilityView(facility, self._state.lenders[facility.lender_id], per_state, locked))
        return Page(tuple(views), len(ordered), window)

    def tapes(self, where: TapeFilter, window: Window) -> Page[TapeView]:
        found = [
            tape
            for tape in self._state.tapes.values()
            if (where.facility_id is None or tape.facts.facility_id == where.facility_id)
            and (where.status is None or tape.status is where.status)
            and (where.kind is None or tape.facts.kind is where.kind)
        ]
        page = _page(_newest_first(found, lambda t: t.facts.uploaded_at, lambda t: t.submission_id), window)
        return Page(tuple(self._view(tape) for tape in page.items), page.total, window)

    def tape(self, submission_id: uuid.UUID) -> TapeView | None:
        tape = self._state.tapes.get(submission_id)
        return self._view(tape) if tape is not None else None

    def _view(self, tape: TapeSubmission) -> TapeView:
        key = tape.submission_id
        items = self._state.items.get(key, [])
        fixed = sum(
            1
            for item in items
            if any(i.action is CleaningAction.FIXED for i in item.issues)
            and not any(i.action is CleaningAction.REJECTED for i in item.issues)
        )
        not_passed = {
            loan_id: tuple(r for r in results if r.outcome is not CheckOutcome.PASS)
            for (submission_id, loan_id), results in self._state.checks.items()
            if submission_id == key and any(r.outcome is not CheckOutcome.PASS for r in results)
        }
        requests = self._tape_requests(key)
        submitted = sum(r.item_count for r in requests if r.request_id in self._state.sent_at)
        results = Counter(
            item.result
            for request in requests
            for item in self._state.request_items.get(request.request_id, [])
            if item.result is not None
        )
        dispositions = Counter(item.disposition for item in items)
        facts = TapeCountFacts(tape.facts.row_count, dispositions, fixed, not_passed, submitted, results)
        entries = [
            entry
            for entry in self._state.audit_log
            if entry.object_type == AuditObjectType.TAPE_SUBMISSION.value
            and entry.object_id == key
            and entry.action in STAGE_ACTIONS
        ]
        return TapeView(tape, facts.counts(), stage_history(entries))

    def _tape_requests(self, submission_id: uuid.UUID) -> list[RegistryRequest]:
        return [
            r
            for r in self._state.requests.values()
            if r.submission_id == submission_id and r.origin is RequestOrigin.TAPE
        ]

    def tape_items(
        self, submission_id: uuid.UUID, disposition: RowDisposition | None, window: Window
    ) -> Page[TapeItemView]:
        items = sorted(self._state.items.get(submission_id, []), key=lambda item: item.row_number)
        page = _page([i for i in items if disposition is None or i.disposition is disposition], window)
        return Page(tuple(self._item(submission_id, item) for item in page.items), page.total, window)

    def _item(self, submission_id: uuid.UUID, item: NewItem) -> TapeItemView:
        loan = self._state.loans.get(item.loan_id) if item.loan_id is not None else None
        registry = None
        if item.loan_id is not None:
            for request in self._tape_requests(submission_id):
                registry = self._outcome(request, item.loan_id) or registry
        return TapeItemView(
            row_number=item.row_number,
            raw_id=item.raw_id,
            disposition=item.disposition,
            loan_id=item.loan_id,
            loan_state=loan.state if loan is not None else None,
            issues=self._issues(item),
            checks=self._checks(submission_id, item.loan_id) if item.loan_id is not None else (),
            registry=registry,
        )

    def _issues(self, item: NewItem) -> tuple[IssueView, ...]:
        views = [
            IssueView(
                self._state.issue_ids[(item.raw_id, i.field, i.problem.value)], i.field, i.problem, i.action
            )
            for i in item.issues
        ]
        return tuple(sorted(views, key=lambda v: (v.field, v.problem.value, str(v.issue_id))))

    def _checks(self, submission_id: uuid.UUID, loan_id: uuid.UUID) -> tuple[CheckView, ...]:
        views = []
        for result in self._state.checks.get((submission_id, loan_id), []):
            check_id, at = self._state.check_facts[(submission_id, loan_id, result.check_type.value)]
            views.append(
                CheckView(check_id, result.check_type, result.outcome, result.reason, result.evidence, at)
            )
        return tuple(sorted(views, key=lambda view: CHECK_ORDER[view.check_type]))

    def _outcome(self, request: RegistryRequest, loan_id: uuid.UUID) -> ItemOutcomeView | None:
        for item in self._state.request_items.get(request.request_id, []):
            if item.loan_id == loan_id:
                return _outcome_of(request, self._state.results.get((request.request_id, item.item_ref)))
        return None

    # -- loans and lineage ---------------------------------------------------------------------------

    def _loan_view(self, loan_id: uuid.UUID) -> LoanView:
        record = self._state.loans[loan_id].record
        count = sum(
            1 for a in self._state.alerts.values() if a.record.loan_id == loan_id and a.status in OPEN
        )
        return LoanView(record, count)

    def _loans(self, matches: Callable[[uuid.UUID], bool]) -> list[LoanView]:
        found = [self._loan_view(loan_id) for loan_id in self._state.loans if matches(loan_id)]
        return _newest_first(found, lambda v: v.record.updated_at, lambda v: v.record.loan_id)

    def loans(self, where: LoanFilter, window: Window) -> Page[LoanView]:
        tape_items = self._state.items.get(where.submission_id, []) if where.submission_id else None
        on_tape = {item.loan_id for item in tape_items or []} if tape_items is not None else None

        def matches(loan_id: uuid.UUID) -> bool:
            loan = self._state.loans[loan_id]
            return (
                (where.facility_id is None or loan.record.facility_id == where.facility_id)
                and (where.state is None or loan.state is where.state)
                and (on_tape is None or loan_id in on_tape)
            )

        return _page(self._loans(matches), window)

    def search_loans(self, search: LoanSearch, limit: int) -> Page[LoanView]:
        def matches(loan_id: uuid.UUID) -> bool:
            record = self._state.loans[loan_id].record
            return (search.vin is None or record.terms.vin.value == search.vin) and (
                search.lender_loan_number is None
                or record.lender_loan_number.value == search.lender_loan_number
            )

        return _page(self._loans(matches), Window(limit, 0))

    def loan(self, loan_id: uuid.UUID) -> LoanView | None:
        return self._loan_view(loan_id) if loan_id in self._state.loans else None

    def lineage(self, loan_id: uuid.UUID) -> LineageView | None:
        if loan_id not in self._state.loans:
            return None
        appeared = [
            (self._state.tapes[submission_id], item)
            for submission_id, items in self._state.items.items()
            for item in items
            if item.loan_id == loan_id and submission_id in self._state.tapes
        ]
        appeared.sort(key=lambda pair: (pair[0].facts.uploaded_at, str(pair[0].submission_id)))
        tokens = [
            TokenView(
                t.kind,
                t.value.value,
                str(t.key_version),
                self._state.token_times[(loan_id, t.kind.value, str(t.key_version))],
            )
            for t in self._state.tokens.get(loan_id, [])
        ]
        alerts = sorted(
            (a for a in self._state.alerts.values() if a.record.loan_id == loan_id),
            key=lambda a: (a.record.received_at, str(a.record.alert_id)),
        )
        return LineageView(
            loan=self._loan_view(loan_id),
            steps=tuple(self._step(tape, item, loan_id) for tape, item in appeared),
            tokens=tuple(sorted(tokens, key=lambda t: (t.key_version, TOKEN_ORDER[t.kind]))),
            alerts=tuple(alerts),
        )

    def _raw(self, submission_id: uuid.UUID, raw_id: uuid.UUID) -> StoredRawRow:
        return next(row for row in self._state.raw_rows[submission_id] if row.raw_id == raw_id)

    def _step(self, tape: TapeSubmission, item: NewItem, loan_id: uuid.UUID) -> LineageStep:
        facts = tape.facts
        raw = self._raw(tape.submission_id, item.raw_id)
        header = self._state.layouts[tape.submission_id].header_cells
        raw_view = RawRowView(
            raw.raw_id,
            raw.row_number,
            dict(raw_payload(header, raw.cells)),
            tuple(raw.cells),
            raw.text,
            raw.row_sha256,
            self._state.raw_received[raw.raw_id],
        )
        request = self._request(tape.submission_id, loan_id)
        return LineageStep(
            tape=TapeRef(
                facts.submission_id, facts.kind, facts.file_name, facts.file_sha256, facts.as_of_date
            ),
            disposition=item.disposition,
            raw_row=raw_view,
            cleaning_issues=self._issues(item),
            checks=self._checks(tape.submission_id, loan_id),
            registry_request=request,
            certificate=self._certificate_of(request.request_id, tape.submission_id) if request else None,
        )

    def _request(self, submission_id: uuid.UUID, loan_id: uuid.UUID) -> RequestView | None:
        carrying = [
            r
            for r in self._state.requests.values()
            if r.submission_id == submission_id
            and any(item.loan_id == loan_id for item in self._state.request_items.get(r.request_id, []))
        ]
        if not carrying:
            return None

        def order(r: RegistryRequest) -> tuple[bool, bool, float, str]:
            """A resubmission first, then unsent, then the latest sent, ties by id (the SQL order)."""
            sent = self._state.sent_at.get(r.request_id)
            resubmit_first = r.origin is not RequestOrigin.RESUBMIT
            return resubmit_first, sent is not None, -sent.timestamp() if sent else 0.0, str(r.request_id)

        request = min(carrying, key=order)
        outcome = self._outcome(request, loan_id)
        assert outcome is not None
        return RequestView(
            request_id=request.request_id,
            kind=request.kind,
            origin=request.origin,
            idempotency_key=request.idempotency_key.value,
            item_count=request.item_count,
            attempts=request.attempts,
            sent_at=self._state.sent_at.get(request.request_id),
            response_status=request.response_status,
            outcome=outcome,
        )

    def _certificate_of(self, request_id: uuid.UUID, submission_id: uuid.UUID) -> CertificateView | None:
        rows = [c for c in self._state.certificates if c.request_id == request_id]
        best = self._best(rows)
        return CertificateView.of(best, submission_id) if best is not None else None

    @staticmethod
    def _best(rows: list[Certificate]) -> Certificate | None:
        """The verified row, else the latest received (ties by row id)."""
        newest = _newest_first(rows, lambda c: c.received_at, lambda c: c.certificate_row_id)
        ordered = sorted(newest, key=lambda c: not c.verified)
        return ordered[0] if ordered else None

    # -- alerts and certificates ---------------------------------------------------------------------

    def alerts(self, where: AlertFilter, window: Window) -> Page[Alert]:
        found = [
            a
            for a in self._state.alerts.values()
            if (where.status is None or a.status is where.status)
            and (where.match_kind is None or a.record.match.match_kind is where.match_kind)
            and (where.loan_id is None or a.record.loan_id == where.loan_id)
        ]
        return _page(
            _newest_first(found, lambda a: a.record.received_at, lambda a: a.record.alert_id), window
        )

    def alert(self, alert_id: uuid.UUID) -> Alert | None:
        return self._state.alerts.get(alert_id)

    def _submission_of(self, certificate: Certificate) -> uuid.UUID:
        return self._state.requests[certificate.request_id].submission_id

    def certificates(self, where: CertificateFilter, window: Window) -> Page[CertificateView]:
        found = [
            CertificateView.of(c, self._submission_of(c))
            for c in self._state.certificates
            if (where.verified is None or c.verified is where.verified)
            and (where.submission_id is None or self._submission_of(c) == where.submission_id)
        ]
        ordered = _newest_first(
            found, lambda v: v.certificate.received_at, lambda v: v.certificate.certificate_row_id
        )
        return _page(ordered, window)

    def certificate(self, certificate_id: uuid.UUID) -> CertificateView | None:
        best = self._best([c for c in self._state.certificates if c.certificate_id == certificate_id])
        return CertificateView.of(best, self._submission_of(best)) if best is not None else None


class MemoryAuditPages:
    """The committed audit log, in seq order."""

    def __init__(self, state: MemoryState) -> None:
        self._state = state

    def page(self, where: AuditFilter, window: Window) -> Page[AuditEntry]:
        found = [
            e
            for e in sorted(self._state.audit_log, key=lambda entry: entry.seq)
            if e.seq > where.after_seq
            and (where.action is None or e.action == where.action)
            and (where.object_type is None or e.object_type == where.object_type)
            and (where.object_id is None or e.object_id == where.object_id)
            and (where.actor_user_id is None or e.actor_user_id == where.actor_user_id)
        ]
        return _page(found, window)

    def about(self, object_ids: Collection[uuid.UUID], limit: int) -> tuple[AuditEntry, ...]:
        wanted = set(object_ids)
        found = [
            e for e in sorted(self._state.audit_log, key=lambda entry: entry.seq) if e.object_id in wanted
        ]
        return tuple(found[:limit])
