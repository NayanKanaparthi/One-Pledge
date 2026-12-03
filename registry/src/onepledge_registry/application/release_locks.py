"""ReleaseLocks: one RELEASE item (`registry.yaml`, the double's `submissions.py` `_release`).

When the caller holds the active lock on the asset token: `LOCK_RELEASED`, and every OPEN case on
that lock becomes `CLEARED_LATE_RELEASE` with its own `CASE_RESOLVED` and one `CASE_UPDATE` per
party. The result is RELEASED with the lock id. When it does not (no lock, or another member's):
REJECTED with reason `NOT_HOLDER`, and nothing changes.
"""

from __future__ import annotations

from dataclasses import replace

from onepledge_registry.application.ports import IdSource
from onepledge_registry.application.recording import Step
from onepledge_registry.domain.cases import resolved_payload
from onepledge_registry.domain.ledger import EventType
from onepledge_registry.domain.outbox import MessageType, OutboxMessage
from onepledge_registry.domain.submission import NOT_HOLDER, ItemResult, SubmissionItem
from onepledge_registry.domain.tokens import CaseStatus, ItemOutcome


class ReleaseLocks:
    """Releases the caller's lock on one asset token."""

    def __init__(self, ids: IdSource) -> None:
        self._ids = ids

    def within(self, step: Step, item: SubmissionItem) -> ItemResult:
        """The RELEASED or REJECTED result of `item`."""
        lock = step.transaction.lock_on(item.asset_token)
        if lock is None or lock.member_id != step.member_id:
            return ItemResult(item.item_ref, item.asset_token, ItemOutcome.REJECTED, reason=NOT_HOLDER)
        released = step.record(EventType.LOCK_RELEASED, lock.released_payload(step.submission_id))
        step.transaction.release_lock(lock.lock_id, released.seq)
        late_release = CaseStatus.CLEARED_LATE_RELEASE
        for case in step.transaction.open_cases_on(lock.lock_id):
            event = step.record(EventType.CASE_RESOLVED, resolved_payload(case.case_id, late_release))
            step.transaction.resolve_case(case.case_id, late_release, event.seq)
            closed = replace(case, status=late_release, resolved_seq=event.seq)
            for party in closed.parties():
                update = closed.update_payload(party)
                message = OutboxMessage(self._ids.new_id(), party, MessageType.CASE_UPDATE, step.now, update)
                step.transaction.enqueue(message)
        return ItemResult(item.item_ref, item.asset_token, ItemOutcome.RELEASED, lock.lock_id, False)
