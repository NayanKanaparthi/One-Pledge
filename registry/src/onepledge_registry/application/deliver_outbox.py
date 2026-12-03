"""DeliverOutbox: a member's outbox, at least once until acknowledged (`GET /v1/outbox`, ack; SPEC 7).

The messages were queued by the transactions that caused them: one `ALERT` per party of a new case
(each with that party's own asset token), one `CASE_UPDATE` per party of a resolved case, one
`CHECKPOINT` per member for every checkpoint. A page holds the oldest unacknowledged messages of
the caller only. An acknowledgement is idempotent; a message of another member is answered like
one that does not exist (the double's `Outbox`).
"""

from __future__ import annotations

from onepledge_registry.application.ports import Clock, OutboxRecords
from onepledge_registry.domain.errors import OutboxMessageNotFoundError
from onepledge_registry.domain.outbox import OutboxPage


class DeliverOutbox:
    """Pages and acknowledges one member's messages."""

    def __init__(self, records: OutboxRecords, clock: Clock) -> None:
        self._records = records
        self._clock = clock

    def page(self, member_id: str, limit: int) -> OutboxPage:
        """At most `limit` unacknowledged messages, oldest first, and whether more are waiting."""
        return OutboxPage.of(self._records.waiting(member_id, limit + 1), limit)

    def ack(self, member_id: str, message_id: str) -> None:
        """Acknowledge one of the member's messages; repeating it is harmless."""
        if not self._records.acknowledge(member_id, message_id, self._clock.now()):
            raise OutboxMessageNotFoundError
