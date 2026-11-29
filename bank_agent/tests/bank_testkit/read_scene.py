"""One tape of three rows stored through the ports, for the tests of the read model and the read use
cases (SPEC 17.3, 18.1): a fixed accepted row, a held accepted row and a rejected row; the first loan
sent, locked, certified and alerted."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from bank_testkit.backends import PortWorld
from bank_testkit.memory.bank import vins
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
from onepledge_bank_agent.application.read_models import Window
from onepledge_bank_agent.domain.audit import Actor, AuditDraft
from onepledge_bank_agent.domain.enums import (
    AuditAction,
    AuditObjectType,
    CheckOutcome,
    CleaningAction,
    CleaningProblem,
    RegistryItemResult,
    RowDisposition,
    TapeStatus,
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
