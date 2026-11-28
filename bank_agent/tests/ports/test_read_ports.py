"""`ReadModel` and `AuditLog`: the views of the API and the command line, built from what the ports stored
(SPEC 17.3, 18.1). Each order is total and the same in memory and in PostgreSQL."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from bank_testkit.backends import PortWorld
from bank_testkit.memory.bank import vins
from bank_testkit.parity import parity
from bank_testkit.records import (
    alert,
    answer,
    at,
    certificate,
    check_results,
    outcome,
    planned,
    raw_rows,
    request,
    tokens,
)
from bank_testkit.tapes import SUMMIT_LAYOUT
from onepledge_bank_agent.application.audit_entries import stage_advanced
from onepledge_bank_agent.application.ports import NewItem
from onepledge_bank_agent.application.read_models import (
    AlertFilter,
    AuditFilter,
    CertificateFilter,
    LoanFilter,
    LoanSearch,
    TapeFilter,
    Window,
)
from onepledge_bank_agent.domain.audit import Actor, AuditDraft
from onepledge_bank_agent.domain.enums import (
    AlertStatus,
    AuditAction,
    AuditObjectType,
    CertificateFailure,
    CheckOutcome,
    CleaningAction,
    CleaningProblem,
    LoanState,
    MatchKind,
    RegistryItemResult,
    RowDisposition,
    TapeKind,
    TapeStatus,
    TokenKind,
)
from onepledge_bank_agent.domain.loan import Loan
from onepledge_bank_agent.domain.tape import TapeSubmission
from onepledge_bank_agent.domain.values import CleaningIssue

ALL = Window(200, 0)


@dataclass(frozen=True)
class Scene:
    """One tape of three rows: a fixed accepted row, a held accepted row and a rejected row; the first loan
    sent, locked, certified and alerted."""

    tape: TapeSubmission
    raw_ids: tuple[uuid.UUID, ...]
    locked: Loan
    held: Loan
    request_id: uuid.UUID
    certificate_id: uuid.UUID


FIXED = CleaningIssue("vin", CleaningProblem.VIN_CASE_NORMALISED, CleaningAction.FIXED)
TRIMMED = CleaningIssue("borrower_ref", CleaningProblem.WHITESPACE_TRIMMED, CleaningAction.FIXED)
REJECTED = CleaningIssue("vin", CleaningProblem.VIN_CHECK_DIGIT_INVALID, CleaningAction.REJECTED)


def scene(ports: PortWorld, uploaded: float = 1) -> Scene:
    tape = ports.tape(at(uploaded))
    sid = tape.submission_id
    with ports.units() as unit:
        unit.raw_rows.add_many(sid, raw_rows(SUMMIT_LAYOUT.header_cells, 3), at(uploaded))
        unit.record(
            AuditDraft(AuditAction.TAPE_UPLOADED, Actor.system(), AuditObjectType.TAPE_SUBMISSION, sid)
        )
        unit.commit()
    with ports.units() as unit:
        raws = [row.raw_id for row in unit.raw_rows.list_for(sid)]
    locked, held = ports.loans(sid, vins(2, start=int(uploaded * 100)))
    items = [
        NewItem(uuid.uuid4(), raws[0], 1, RowDisposition.ACCEPTED_NEW, locked.loan_id, (TRIMMED, FIXED)),
        NewItem(uuid.uuid4(), raws[1], 2, RowDisposition.ACCEPTED_NEW, held.loan_id, ()),
        NewItem(uuid.uuid4(), raws[2], 3, RowDisposition.REJECTED, None, (FIXED, REJECTED)),
    ]
    made = request(sid)
    with ports.units() as unit:
        unit.items.add_many(sid, items)
        unit.checks.add(sid, locked.loan_id, check_results(CheckOutcome.PASS), at(uploaded + 1))
        unit.checks.add(sid, held.loan_id, check_results(CheckOutcome.FAIL), at(uploaded + 1))
        unit.tokens.add_many({locked.loan_id: tokens(locked.loan_id)}, at(uploaded + 2))
        unit.requests.add(made, planned([locked.loan_id]))
        unit.record(stage_advanced(sid, TapeStatus.RECEIVED, TapeStatus.CLEANED, {}))
        unit.commit()
    with ports.units() as unit:
        unit.requests.mark_sent(made.request_id, at(uploaded + 3))
        unit.commit()
    item_ref = planned_ref(ports, made.request_id)
    result, stored = outcome(item_ref, RegistryItemResult.LOCKED)
    given = answer(made, [result])
    with ports.units() as unit:
        unit.requests.store_answer(made.request_id, given, at(uploaded + 4))
        unit.requests.store_result(made.request_id, result, stored)
        unit.evidence.certificates.add(
            certificate(made.request_id, given.certificate_id, received=at(uploaded + 5))
        )
        unit.alerts.add(alert(locked.loan_id, received=at(uploaded + 6)))
        unit.commit()
    return Scene(tape, tuple(raws), locked, held, made.request_id, given.certificate_id)


def planned_ref(ports: PortWorld, request_id: uuid.UUID) -> uuid.UUID:
    with ports.units() as unit:
        return unit.requests.items(request_id)[0].item_ref


class TestTapes:
    @parity("ReadModel.tape", "ReadModel.tapes")
    def test_a_tape_shows_counts_derived_from_its_rows_and_its_stage_history(self, ports: PortWorld) -> None:
        made = scene(ports)
        with ports.reads() as session:
            view = session.records.tape(made.tape.submission_id)
            assert session.records.tape(uuid.uuid4()) is None
            page = session.records.tapes(TapeFilter(), ALL)
        assert view is not None and [v.tape.submission_id for v in page.items] == [made.tape.submission_id]
        assert page.items[0].counts == view.counts and page.items[0].stage_history == view.stage_history
        counts = view.counts
        assert (counts.rows, counts.rows_rejected, counts.rows_fixed) == (1, 1, 1)
        assert (counts.loans_accepted, counts.loans_held_local, counts.items_submitted) == (2, 1, 1)
        assert (counts.items_locked, counts.items_conflict, counts.items_released, counts.items_rejected) == (
            1,
            0,
            0,
            0,
        )
        assert [mark.status for mark in view.stage_history] == [TapeStatus.RECEIVED, TapeStatus.CLEANED]

    @parity("ReadModel.tapes")
    def test_tapes_are_newest_first_filtered_and_paged(self, ports: PortWorld) -> None:
        older, newer = ports.tape(at(1)), ports.tape(at(5))
        other = ports.tape(at(3), facility_id=ports.other_facility.facility_id, kind=TapeKind.BACK_BOOK)
        with ports.reads() as session:
            everything = session.records.tapes(TapeFilter(), ALL)
            mine = session.records.tapes(TapeFilter(facility_id=ports.facility.facility_id), ALL)
            back_book = session.records.tapes(TapeFilter(kind=TapeKind.BACK_BOOK), ALL)
            received = session.records.tapes(TapeFilter(status=TapeStatus.RECEIVED), Window(1, 1))
            none = session.records.tapes(TapeFilter(status=TapeStatus.COMPLETED), ALL)
        ids = [v.tape.submission_id for v in everything.items]
        assert ids == [newer.submission_id, other.submission_id, older.submission_id]
        assert [v.tape.submission_id for v in mine.items] == [newer.submission_id, older.submission_id]
        assert [v.tape.submission_id for v in back_book.items] == [other.submission_id]
        assert received.total == 3 and [v.tape.submission_id for v in received.items] == [other.submission_id]
        assert none.total == 0 and none.items == ()

    @parity("ReadModel.tape_items")
    def test_items_show_each_rows_issues_checks_and_registry_answer(self, ports: PortWorld) -> None:
        made = scene(ports)
        with ports.reads() as session:
            page = session.records.tape_items(made.tape.submission_id, None, ALL)
            rejected = session.records.tape_items(made.tape.submission_id, RowDisposition.REJECTED, ALL)
            second = session.records.tape_items(made.tape.submission_id, None, Window(1, 1))
        first, held, refused = page.items
        assert page.total == 3 and [i.row_number for i in page.items] == [1, 2, 3]
        assert first.loan_id == made.locked.loan_id and first.loan_state is LoanState.PENDING
        assert [(i.field, i.problem) for i in first.issues] == [
            ("borrower_ref", TRIMMED.problem),
            ("vin", FIXED.problem),
        ]
        assert [c.check_type for c in first.checks] == [c.check_type for c in check_results()]
        assert first.registry is not None and first.registry.result is RegistryItemResult.LOCKED
        assert (
            first.registry.request_id == made.request_id
            and first.registry.certificate_id == made.certificate_id
        )
        assert held.registry is None and {c.outcome for c in held.checks} == {CheckOutcome.FAIL}
        assert refused.loan_id is None and refused.checks == () and refused.registry is None
        assert [i.problem for i in refused.issues] == [FIXED.problem, REJECTED.problem]
        assert rejected.total == 1 and rejected.items[0].raw_id == made.raw_ids[2]
        assert second.items[0].row_number == 2

    @parity("ReadModel.facilities")
    def test_facilities_are_ordered_by_name_with_loan_counts_and_the_locked_balance(
        self, ports: PortWorld
    ) -> None:
        made = scene(ports)
        with ports.units() as unit:
            loan = unit.loans.get_many([made.locked.loan_id])[made.locked.loan_id]
            loan.lock(at(9))
            unit.loans.save(loan)
            unit.commit()
        with ports.reads() as session:
            page = session.records.facilities(ALL)
            second = session.records.facilities(Window(1, 1))
        names = [view.facility.name for view in page.items]
        assert names == sorted(names) and page.total == 2 and second.items == page.items[1:]
        mine = next(view for view in page.items if view.facility.facility_id == ports.facility.facility_id)
        assert (
            mine.lender == ports.lender
            and mine.locked_balance_cents == made.locked.record.current_balance.cents
            and type(mine.locked_balance_cents) is int  # a SQL sum is a Decimal until it is converted
        )
        assert dict(mine.loan_counts) == {
            state: {LoanState.LOCKED: 1, LoanState.PENDING: 1}.get(state, 0) for state in LoanState
        }


class TestLoans:
    @parity("ReadModel.loans", "ReadModel.loan")
    def test_loans_are_most_recently_changed_first_with_their_open_alerts(self, ports: PortWorld) -> None:
        made = scene(ports)
        with ports.units() as unit:
            loan = unit.loans.get_many([made.held.loan_id])[made.held.loan_id]
            loan.hold_local(at(20))
            unit.loans.save(loan)
            unit.commit()
        other_tape = ports.tape(at(30))
        [elsewhere] = ports.loans(
            other_tape.submission_id, vins(1, start=9000), ports.other_facility.facility_id
        )
        with ports.reads() as session:
            everything = session.records.loans(LoanFilter(), ALL)
            on_tape = session.records.loans(LoanFilter(submission_id=made.tape.submission_id), ALL)
            held = session.records.loans(LoanFilter(state=LoanState.HELD_LOCAL), ALL)
            other = session.records.loans(LoanFilter(facility_id=ports.other_facility.facility_id), ALL)
            one = session.records.loan(made.locked.loan_id)
            assert session.records.loan(uuid.uuid4()) is None
        assert everything.items[0].record.loan_id == made.held.loan_id  # changed last
        assert {v.record.loan_id for v in on_tape.items} == {made.locked.loan_id, made.held.loan_id}
        assert [v.record.loan_id for v in held.items] == [made.held.loan_id]
        assert [v.record.loan_id for v in other.items] == [elsewhere.loan_id]
        assert one is not None and one.open_alert_count == 1 and one.record == made.locked.record

    @parity("ReadModel.search_loans")
    def test_a_search_matches_the_exact_vin_or_loan_number(self, ports: PortWorld) -> None:
        made = scene(ports)
        vin = made.locked.terms.vin.value
        with ports.reads() as session:
            by_vin = session.records.search_loans(LoanSearch(vin=vin), 50)
            by_number = session.records.search_loans(LoanSearch(lender_loan_number="SAF-1"), 1)
            both = session.records.search_loans(LoanSearch(vin=vin, lender_loan_number="SAF-2"), 50)
        assert [v.record.loan_id for v in by_vin.items] == [made.locked.loan_id]
        assert by_number.total == 2 and len(by_number.items) == 1 and by_number.window == Window(1, 0)
        assert both.total == 0

    @parity("ReadModel.lineage")
    def test_the_lineage_holds_each_step_with_its_proofs_the_codes_and_the_alerts(
        self, ports: PortWorld
    ) -> None:
        made = scene(ports)
        with ports.reads() as session:
            lineage = session.records.lineage(made.locked.loan_id)
            held = session.records.lineage(made.held.loan_id)
            assert session.records.lineage(uuid.uuid4()) is None
        assert lineage is not None and held is not None
        [step] = lineage.steps
        assert (
            step.tape.submission_id == made.tape.submission_id
            and step.disposition is RowDisposition.ACCEPTED_NEW
        )
        assert step.raw_row.raw_id == made.raw_ids[0] and step.raw_row.raw_cells[0] == "r1c0"
        assert step.raw_row.raw_payload[SUMMIT_LAYOUT.header_cells[0]] == "r1c0"
        assert [c.evidence for c in step.checks] == [r.evidence for r in check_results()]
        assert step.registry_request is not None and step.registry_request.attempts == 1
        assert step.registry_request.sent_at == at(4) and step.registry_request.response_status == 201
        assert step.registry_request.outcome.result is RegistryItemResult.LOCKED
        assert (
            step.certificate is not None
            and step.certificate.certificate.certificate_id == made.certificate_id
        )
        assert [t.kind for t in lineage.tokens] == list(TokenKind) and lineage.tokens[0].created_at == at(3)
        assert len(lineage.alerts) == 1 and lineage.audit == ()
        assert held.tokens == () and held.alerts == () and held.steps[0].registry_request is None


class TestRecords:
    @parity("ReadModel.alerts", "ReadModel.alert")
    def test_alerts_are_newest_first_and_filtered(self, ports: PortWorld) -> None:
        made = scene(ports)
        later = alert(made.held.loan_id, received=at(50))
        with ports.units() as unit:
            unit.alerts.add(later)
            unit.commit()
        with ports.reads() as session:
            everything = session.records.alerts(AlertFilter(), ALL)
            on_loan = session.records.alerts(AlertFilter(loan_id=made.locked.loan_id), ALL)
            exact = session.records.alerts(
                AlertFilter(status=AlertStatus.NEW, match_kind=MatchKind.EXACT), Window(1, 0)
            )
            likely = session.records.alerts(AlertFilter(match_kind=MatchKind.LIKELY), ALL)
            one = session.records.alert(later.record.alert_id)
            assert session.records.alert(uuid.uuid4()) is None
        assert [a.record.loan_id for a in everything.items] == [made.held.loan_id, made.locked.loan_id]
        assert [a.record.loan_id for a in on_loan.items] == [made.locked.loan_id]
        assert exact.total == 2 and exact.items[0].record == later.record
        assert likely.total == 0 and one is not None and one.record == later.record

    @parity("ReadModel.certificates", "ReadModel.certificate")
    def test_certificates_list_every_row_and_one_certificate_prefers_its_verified_row(
        self, ports: PortWorld
    ) -> None:
        made = scene(ports)
        failed = certificate(
            made.request_id, made.certificate_id, failure=CertificateFailure.BAD_SIGNATURE, received=at(40),
            signature="YmFk",
        )  # fmt: skip
        with ports.units() as unit:
            unit.evidence.certificates.add(failed)
            unit.commit()
        with ports.reads() as session:
            everything = session.records.certificates(CertificateFilter(), ALL)
            proven = session.records.certificates(CertificateFilter(verified=True), ALL)
            mine = session.records.certificates(
                CertificateFilter(submission_id=made.tape.submission_id), Window(1, 0)
            )
            elsewhere = session.records.certificates(CertificateFilter(submission_id=uuid.uuid4()), ALL)
            one = session.records.certificate(made.certificate_id)
            assert session.records.certificate(uuid.uuid4()) is None
        assert [v.certificate.verified for v in everything.items] == [False, True]  # newest first
        assert {v.submission_id for v in everything.items} == {made.tape.submission_id}
        assert proven.total == 1 and mine.total == 2 and len(mine.items) == 1 and elsewhere.total == 0
        assert one is not None and one.certificate.verified


class TestAuditLog:
    @parity("AuditLog.page", "AuditLog.about")
    def test_pages_follow_seq_and_filters_and_about_names_given_objects_oldest_first(
        self, ports: PortWorld
    ) -> None:
        user_entry = ports.user
        object_a, object_b = uuid.uuid4(), uuid.uuid4()
        with ports.units() as unit:
            for target in (object_a, object_b, object_a):
                unit.record(
                    AuditDraft(AuditAction.LOAN_STATE_CHANGED, Actor.system(), AuditObjectType.LOAN, target)
                )
            unit.commit()
        with ports.reads() as session:
            everything = session.audit.page(AuditFilter(), ALL)
            after = session.audit.page(AuditFilter(after_seq=everything.items[0].seq), ALL)
            changes = session.audit.page(AuditFilter(action="LOAN_STATE_CHANGED", object_type="LOAN"), ALL)
            on_a = session.audit.page(AuditFilter(object_id=object_a), Window(1, 1))
            by_user = session.audit.page(AuditFilter(actor_user_id=user_entry), ALL)
            about = session.audit.about({object_a, object_b}, 2)
        seqs = [entry.seq for entry in everything.items]
        assert seqs == sorted(seqs) and after.total == everything.total - 1
        assert changes.total == 3 and on_a.total == 2 and len(on_a.items) == 1 and by_user.total == 0
        assert [entry.object_id for entry in about] == [object_a, object_b]
        assert about[0].seq < about[1].seq
