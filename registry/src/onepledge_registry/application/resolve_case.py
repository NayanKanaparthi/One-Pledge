"""ResolveCase: `POST /v1/cases/{case_id}/resolution` (`registry.yaml` `postCasePosition`, SPEC_DECISIONS 22).

In one unit of work holding the ledger's write lock, as the double's `record_position` does:

1. The case must be one the caller is a party to, otherwise CaseNotFoundError (404), so another
   member's case is answered like one that does not exist.
2. The position is recorded by the rules of `RecordedCase.record`: the same position again changes
   nothing; the other position on an open case is PositionAlreadyRecordedError (409); a closed case
   accepts only the position the caller already recorded, else CaseAlreadyResolvedError (409).
3. When both parties have recorded the same position the case resolves (DATA_ERROR gives
   CLEARED_DATA_ERROR, CONFIRMED_DOUBLE_PLEDGE gives CONFIRMED): `CASE_RESOLVED`, then one
   `CASE_UPDATE` per party, holder first, with that party's own asset token. A CLEARED_DATA_ERROR
   pair is then exempt from Rule C. Like the double, no checkpoint is signed here; the next
   submission's checkpoint covers the event.

The answer is the case as the caller sees it after recording the position.
"""

from __future__ import annotations

from onepledge_registry.application.ports import CaseTransaction, Clock, IdSource, UnitOfWork
from onepledge_registry.domain.cases import RecordedCase, resolved_payload
from onepledge_registry.domain.errors import CaseNotFoundError
from onepledge_registry.domain.ledger import EventType, HashChain, whole_second
from onepledge_registry.domain.outbox import MessageType, OutboxMessage
from onepledge_registry.domain.tokens import Position


class ResolveCase:
    """Records a party's position on a case and resolves the case when both agree."""

    def __init__(self, unit_of_work: UnitOfWork[CaseTransaction], clock: Clock, ids: IdSource) -> None:
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._ids = ids

    def run(self, member_id: str, case_id: str, position: Position) -> RecordedCase:
        """The case after the position, or the 404 or 409 error of the rules above."""
        with self._unit_of_work.begin() as transaction:
            recorded = transaction.case_for_party(case_id, member_id)
            if recorded is None:
                raise CaseNotFoundError
            outcome = recorded.record(member_id, position)
            case = outcome.case
            if outcome.stored:
                transaction.record_position(case_id, case.case.role_of(member_id), position)
            if outcome.resolution is not None:
                now = whole_second(self._clock.now())
                chain = HashChain(transaction.head())
                payload = resolved_payload(case_id, outcome.resolution)
                event = chain.append(EventType.CASE_RESOLVED, payload, now)
                transaction.append(event)
                transaction.resolve_case(case_id, outcome.resolution, event.seq)
                case = case.resolved(outcome.resolution, event.seq)
                for party in case.case.parties():
                    update = case.case.update_payload(party)
                    message = OutboxMessage(self._ids.new_id(), party, MessageType.CASE_UPDATE, now, update)
                    transaction.enqueue(message)
        return case
