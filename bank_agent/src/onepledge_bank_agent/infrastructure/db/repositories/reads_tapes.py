"""`SqlTapeReads`: facilities, submissions and their rows, as the read model shows them.

Counts and stage history are derived by the domain's own functions (`tape_views.py`) from what the
stages stored and from the tape's audit entries, so they cannot drift from the definitions the
in-memory store of the tests uses.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence

from sqlalchemy import ColumnElement, Select, and_, exists, func, select
from sqlalchemy.orm import Session

from onepledge_bank_agent.application.read_models import (
    CheckView,
    FacilityView,
    IssueView,
    ItemOutcomeView,
    Page,
    TapeFilter,
    TapeItemView,
    TapeView,
    Window,
)
from onepledge_bank_agent.domain.audit import AuditEntry
from onepledge_bank_agent.domain.enums import (
    AuditObjectType,
    CheckOutcome,
    CheckReason,
    CheckType,
    CleaningAction,
    LoanState,
    RegistryItemResult,
    RequestOrigin,
    RowDisposition,
)
from onepledge_bank_agent.domain.tape import TapeSubmission
from onepledge_bank_agent.domain.tape_views import STAGE_ACTIONS, TapeCountFacts, stage_history
from onepledge_bank_agent.domain.values import CheckResult
from onepledge_bank_agent.infrastructure.db.models import (
    AuditLogRow,
    CleaningIssueRow,
    FacilityRow,
    LenderRow,
    LoanRow,
    LocalCheckRow,
    RegistryRequestItemRow,
    RegistryRequestRow,
    SubmissionItemRow,
    TapeSubmissionRow,
)
from onepledge_bank_agent.infrastructure.db.repositories.audit_log import audit_entry_from_row
from onepledge_bank_agent.infrastructure.db.repositories.mapping import facility_from_rows, tape_from_row
from onepledge_bank_agent.infrastructure.db.repositories.read_rows import (
    RowGuard,
    check_view,
    checks_in_order,
    issue_key,
    issue_view,
    outcome_view,
)

PASS = CheckOutcome.PASS.value


class SqlTapeReads:
    """Facilities, tapes and tape rows."""

    def __init__(self, session: Session, guard: RowGuard) -> None:
        self._session = session
        self._guard = guard

    def facilities(self, window: Window) -> Page[FacilityView]:
        """Facilities by name, then id, with loan counts by state and the locked balance."""
        total = self._session.execute(select(func.count()).select_from(FacilityRow)).scalar_one()
        statement = (
            select(FacilityRow, LenderRow)
            .join(LenderRow, LenderRow.lender_id == FacilityRow.lender_id)
            .order_by(FacilityRow.name, FacilityRow.facility_id)
            .limit(window.limit)
            .offset(window.offset)
        )
        rows = self._session.execute(statement).all()
        ids = [row[0].facility_id for row in rows]
        counts: dict[uuid.UUID, dict[LoanState, int]] = defaultdict(dict)
        locked: dict[uuid.UUID, int] = defaultdict(int)
        grouped = (
            select(LoanRow.facility_id, LoanRow.state, func.count(), func.sum(LoanRow.current_balance_cents))
            .where(LoanRow.facility_id.in_(ids))
            .group_by(LoanRow.facility_id, LoanRow.state)
        )
        for facility_id, state, count, balance in self._session.execute(grouped):
            counts[facility_id][LoanState(state)] = count
            if state == LoanState.LOCKED.value:
                locked[facility_id] = int(balance)

        def view(row: tuple[FacilityRow, LenderRow]) -> FacilityView:
            both = facility_from_rows(*row)
            per_state = {state: counts[both.facility.facility_id].get(state, 0) for state in LoanState}
            return FacilityView(both.facility, both.lender, per_state, locked[both.facility.facility_id])

        return Page(self._guard.convert(((r[0], r[1]) for r in rows), view, "facilities"), total, window)

    def tapes(self, where: TapeFilter, window: Window) -> Page[TapeView]:
        """Submissions by upload time, newest first, then id."""
        conditions = []
        if where.facility_id is not None:
            conditions.append(TapeSubmissionRow.facility_id == where.facility_id)
        if where.status is not None:
            conditions.append(TapeSubmissionRow.status == where.status.value)
        if where.kind is not None:
            conditions.append(TapeSubmissionRow.kind == where.kind.value)
        total = self._session.execute(
            select(func.count()).select_from(TapeSubmissionRow).where(*conditions)
        ).scalar_one()
        statement = (
            select(TapeSubmissionRow)
            .where(*conditions)
            .order_by(TapeSubmissionRow.uploaded_at.desc(), TapeSubmissionRow.submission_id)
            .limit(window.limit)
            .offset(window.offset)
        )
        tapes = self._guard.convert(
            self._session.execute(statement).scalars(), tape_from_row, "tape_submissions"
        )
        return Page(self._views(tapes), total, window)

    def tape(self, submission_id: uuid.UUID) -> TapeView | None:
        """One submission."""
        row = self._session.get(TapeSubmissionRow, submission_id)
        if row is None:
            return None
        views = self._views(self._guard.convert([row], tape_from_row, "tape_submissions"))
        return views[0] if views else None

    def _views(self, tapes: Sequence[TapeSubmission]) -> tuple[TapeView, ...]:
        ids = [tape.submission_id for tape in tapes]
        facts = _CountFacts(self._session, ids)
        stages = self._stage_entries(ids)
        return tuple(
            TapeView(tape, facts.of(tape).counts(), stage_history(stages.get(tape.submission_id, ())))
            for tape in tapes
        )

    def _stage_entries(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[AuditEntry, ...]]:
        """The audit entries that move each tape, in seq order."""
        statement = (
            select(AuditLogRow)
            .where(
                AuditLogRow.object_type == AuditObjectType.TAPE_SUBMISSION.value,
                AuditLogRow.object_id.in_(ids),
                AuditLogRow.action.in_(sorted(STAGE_ACTIONS)),
            )
            .order_by(AuditLogRow.seq)
        )
        found: dict[uuid.UUID, list[AuditEntry]] = defaultdict(list)
        for entry in self._guard.convert(
            self._session.execute(statement).scalars(), audit_entry_from_row, "audit_log"
        ):
            if entry.object_id is not None:
                found[entry.object_id].append(entry)
        return {key: tuple(value) for key, value in found.items()}

    def tape_items(
        self, submission_id: uuid.UUID, disposition: RowDisposition | None, window: Window
    ) -> Page[TapeItemView]:
        """A submission's rows by row number, with issues, checks and the registry's answer."""
        conditions = [SubmissionItemRow.submission_id == submission_id]
        if disposition is not None:
            conditions.append(SubmissionItemRow.disposition == disposition.value)
        total = self._session.execute(
            select(func.count()).select_from(SubmissionItemRow).where(*conditions)
        ).scalar_one()
        items = list(
            self._session.execute(
                select(SubmissionItemRow)
                .where(*conditions)
                .order_by(SubmissionItemRow.row_number)
                .limit(window.limit)
                .offset(window.offset)
            ).scalars()
        )
        parts = _ItemParts(self._session, self._guard, submission_id, items)
        return Page(self._guard.convert(items, parts.view, "submission_items"), total, window)


class _ItemParts:
    """What the rows of one page of items show: loan states, issues, checks and registry answers."""

    def __init__(
        self, session: Session, guard: RowGuard, submission_id: uuid.UUID, items: list[SubmissionItemRow]
    ) -> None:
        loan_ids = [item.loan_id for item in items if item.loan_id is not None]
        raw_ids = [item.raw_id for item in items]
        states = select(LoanRow.loan_id, LoanRow.state).where(LoanRow.loan_id.in_(loan_ids))
        self.states: dict[uuid.UUID, str] = dict(session.execute(states).all())
        self.issues: dict[uuid.UUID, list[IssueView]] = defaultdict(list)
        issue_rows = session.execute(
            select(CleaningIssueRow).where(CleaningIssueRow.raw_id.in_(raw_ids))
        ).scalars()
        for row in issue_rows:
            self.issues[row.raw_id].append(issue_view(row))
        self.checks: dict[uuid.UUID, list[CheckView]] = defaultdict(list)
        check_rows = session.execute(
            select(LocalCheckRow).where(
                LocalCheckRow.submission_id == submission_id, LocalCheckRow.loan_id.in_(loan_ids)
            )
        ).scalars()
        for check in guard.convert(check_rows, check_view_with_loan, "local_checks"):
            self.checks[check[0]].append(check[1])
        self.outcomes: dict[uuid.UUID, ItemOutcomeView] = {}
        answered = session.execute(
            select(RegistryRequestItemRow, RegistryRequestRow.certificate_id)
            .join(RegistryRequestRow, RegistryRequestRow.request_id == RegistryRequestItemRow.request_id)
            .where(
                RegistryRequestRow.submission_id == submission_id,
                RegistryRequestRow.origin == RequestOrigin.TAPE.value,
                RegistryRequestItemRow.loan_id.in_(loan_ids),
            )
        )
        for item, certificate_id in answered:
            self.outcomes[item.loan_id] = outcome_view(item, certificate_id)

    def view(self, item: SubmissionItemRow) -> TapeItemView:
        """One row."""
        loan_id = item.loan_id
        state = self.states.get(loan_id) if loan_id is not None else None
        return TapeItemView(
            row_number=item.row_number,
            raw_id=item.raw_id,
            disposition=RowDisposition(item.disposition),
            loan_id=loan_id,
            loan_state=LoanState(state) if state is not None else None,
            issues=tuple(sorted(self.issues.get(item.raw_id, []), key=issue_key)),
            checks=checks_in_order(self.checks.get(loan_id, [])) if loan_id is not None else (),
            registry=self.outcomes.get(loan_id) if loan_id is not None else None,
        )


def check_view_with_loan(row: LocalCheckRow) -> tuple[uuid.UUID, CheckView]:
    """A check row and the loan it is about."""
    return row.loan_id, check_view(row)


class _CountFacts:
    """The facts behind the counts of a page of tapes, read with one query per kind of fact."""

    def __init__(self, session: Session, ids: list[uuid.UUID]) -> None:
        self.dispositions: dict[uuid.UUID, dict[RowDisposition, int]] = defaultdict(dict)
        by_disposition = (
            select(SubmissionItemRow.submission_id, SubmissionItemRow.disposition, func.count())
            .where(SubmissionItemRow.submission_id.in_(ids))
            .group_by(SubmissionItemRow.submission_id, SubmissionItemRow.disposition)
        )
        for submission_id, disposition, count in session.execute(by_disposition):
            self.dispositions[submission_id][RowDisposition(disposition)] = count
        self.fixed: dict[uuid.UUID, int] = dict(session.execute(_fixed_rows(ids)).all())
        self.not_passed: dict[uuid.UUID, dict[uuid.UUID, list[CheckResult]]] = defaultdict(
            lambda: defaultdict(list)
        )
        check = LocalCheckRow
        held = select(
            check.submission_id, check.loan_id, check.check_type, check.result, check.reason_code
        ).where(check.submission_id.in_(ids), check.result != PASS)
        for submission_id, loan_id, check_type, result, reason in session.execute(held):
            outcome = CheckResult(CheckType(check_type), CheckOutcome(result), CheckReason(reason))
            self.not_passed[submission_id][loan_id].append(outcome)
        sent = (
            select(RegistryRequestRow.submission_id, func.sum(RegistryRequestRow.item_count))
            .where(
                RegistryRequestRow.submission_id.in_(ids),
                RegistryRequestRow.origin == RequestOrigin.TAPE.value,
                RegistryRequestRow.sent_at.is_not(None),
            )
            .group_by(RegistryRequestRow.submission_id)
        )
        self.submitted = {submission_id: int(count) for submission_id, count in session.execute(sent)}
        self.results: dict[uuid.UUID, dict[RegistryItemResult, int]] = defaultdict(dict)
        for submission_id, answered, count in session.execute(_results(ids)):
            if answered is not None:
                self.results[submission_id][RegistryItemResult(answered)] = count

    def of(self, tape: TapeSubmission) -> TapeCountFacts:
        """The facts of one tape."""
        key = tape.submission_id
        return TapeCountFacts(
            row_count=tape.facts.row_count,
            dispositions=self.dispositions.get(key, {}),
            rows_fixed=self.fixed.get(key, 0),
            not_passed={loan: tuple(results) for loan, results in self.not_passed.get(key, {}).items()},
            items_submitted=self.submitted.get(key, 0),
            results=self.results.get(key, {}),
        )


def _issue_exists(action: CleaningAction) -> ColumnElement[bool]:
    """An issue of this action exists for the item's raw row."""
    return exists().where(
        and_(CleaningIssueRow.raw_id == SubmissionItemRow.raw_id, CleaningIssueRow.action == action.value)
    )


def _fixed_rows(ids: list[uuid.UUID]) -> Select[uuid.UUID, int]:
    """Per tape, the rows with at least one FIXED issue and no REJECTED one."""
    return (
        select(SubmissionItemRow.submission_id, func.count())
        .where(
            SubmissionItemRow.submission_id.in_(ids),
            _issue_exists(CleaningAction.FIXED),
            ~_issue_exists(CleaningAction.REJECTED),
        )
        .group_by(SubmissionItemRow.submission_id)
    )


def _results(ids: list[uuid.UUID]) -> Select[uuid.UUID, str | None, int]:
    """Per tape, the answered items of its own registry requests by result."""
    return (
        select(RegistryRequestRow.submission_id, RegistryRequestItemRow.result, func.count())
        .join(RegistryRequestRow, RegistryRequestRow.request_id == RegistryRequestItemRow.request_id)
        .where(
            RegistryRequestRow.submission_id.in_(ids),
            RegistryRequestRow.origin == RequestOrigin.TAPE.value,
            RegistryRequestItemRow.result.is_not(None),
        )
        .group_by(RegistryRequestRow.submission_id, RegistryRequestItemRow.result)
    )
