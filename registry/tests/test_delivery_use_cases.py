"""The delivery use cases over in-memory records: certificates, the latest checkpoint, the outbox.

The SQL records and the routes are tested in `test_delivery.py`; here each rule is checked alone:
another member's certificate or message is answered like an unknown one, a page holds at most
`limit` messages and says whether more are waiting, and an acknowledgement is idempotent.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from onepledge_registry.application.deliver_outbox import DeliverOutbox
from onepledge_registry.application.fetch_certificate import FetchCertificate
from onepledge_registry.application.fetch_latest_checkpoint import FetchLatestCheckpoint
from onepledge_registry.domain.certificate import SignedCertificate
from onepledge_registry.domain.checkpoint import CheckpointBody, SignedCheckpoint
from onepledge_registry.domain.errors import (
    CertificateNotFoundError,
    NoCheckpointError,
    OutboxMessageNotFoundError,
)
from onepledge_registry.domain.outbox import MessageType, OutboxMessage, OutboxPage, PendingMessage

pytestmark = pytest.mark.unit

MEMBER_A, MEMBER_B = str(uuid.uuid4()), str(uuid.uuid4())
AT = datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)


class Clock:
    def now(self) -> datetime:
        return AT


@dataclass
class Records:
    """`SignedRecords` and `OutboxRecords` in memory."""

    certificates: dict[str, SignedCertificate] = field(default_factory=dict)
    checkpoints: list[SignedCheckpoint] = field(default_factory=list)
    messages: list[PendingMessage] = field(default_factory=list)
    acked: dict[str, datetime] = field(default_factory=dict)

    def certificate(self, certificate_id: str) -> SignedCertificate | None:
        return self.certificates.get(certificate_id)

    def latest_checkpoint(self) -> SignedCheckpoint | None:
        return self.checkpoints[-1] if self.checkpoints else None

    def waiting(self, member_id: str, count: int) -> tuple[PendingMessage, ...]:
        own = [
            m
            for m in self.messages
            if m.message.member_id == member_id and str(m.message.message_id) not in self.acked
        ]
        return tuple(own[:count])

    def acknowledge(self, member_id: str, message_id: str, at: datetime) -> bool:
        if not any(
            str(m.message.message_id) == message_id and m.message.member_id == member_id
            for m in self.messages
        ):
            return False
        self.acked.setdefault(message_id, at)
        return True


def certificate_of(member_id: str) -> SignedCertificate:
    certificate_id = str(uuid.uuid4())
    body = {"certificate_id": certificate_id, "member_id": member_id}
    return SignedCertificate(certificate_id, member_id, str(uuid.uuid4()), 7, body, "a" * 64, "s", "k")


def queue(records: Records, member_id: str, count: int) -> list[PendingMessage]:
    made = [
        PendingMessage(
            OutboxMessage(uuid.uuid4(), member_id, MessageType.CHECKPOINT, AT, {"n": position}), position
        )
        for position in range(1, count + 1)
    ]
    records.messages.extend(made)
    return made


def test_a_certificate_is_returned_only_to_its_member() -> None:
    records = Records()
    own = certificate_of(MEMBER_A)
    records.certificates[own.certificate_id] = own
    fetch = FetchCertificate(records)
    assert fetch.run(MEMBER_A, own.certificate_id) is own
    with pytest.raises(CertificateNotFoundError):
        fetch.run(MEMBER_B, own.certificate_id)
    with pytest.raises(CertificateNotFoundError):
        fetch.run(MEMBER_A, str(uuid.uuid4()))


def test_the_latest_checkpoint_or_no_checkpoint() -> None:
    records = Records()
    fetch = FetchLatestCheckpoint(records)
    with pytest.raises(NoCheckpointError):
        fetch.run()
    for seq in (1, 2):
        records.checkpoints.append(SignedCheckpoint(CheckpointBody(seq, seq + 3, "b" * 64, AT), "s", "k"))
    assert fetch.run().body.checkpoint_seq == 2


def test_a_page_holds_at_most_limit_messages_oldest_first_and_says_whether_more_wait() -> None:
    records = Records()
    made = queue(records, MEMBER_A, 3)
    queue(records, MEMBER_B, 2)
    deliver = DeliverOutbox(records, Clock())
    assert deliver.page(MEMBER_A, 2) == OutboxPage(tuple(made[:2]), has_more=True)
    assert deliver.page(MEMBER_A, 3) == OutboxPage(tuple(made), has_more=False)
    assert deliver.page(MEMBER_A, 200).to_json()["has_more"] is False


def test_an_acknowledged_message_leaves_the_page_and_a_repeat_ack_is_harmless() -> None:
    records = Records()
    first, second = queue(records, MEMBER_A, 2)
    deliver = DeliverOutbox(records, Clock())
    deliver.ack(MEMBER_A, str(first.message.message_id))
    deliver.ack(MEMBER_A, str(first.message.message_id))
    assert records.acked == {str(first.message.message_id): AT}
    assert deliver.page(MEMBER_A, 10).messages == (second,)


def test_another_members_or_an_unknown_message_is_not_found() -> None:
    records = Records()
    (message,) = queue(records, MEMBER_A, 1)
    deliver = DeliverOutbox(records, Clock())
    for member_id, message_id in ((MEMBER_B, str(message.message.message_id)), (MEMBER_A, str(uuid.uuid4()))):
        with pytest.raises(OutboxMessageNotFoundError):
            deliver.ack(member_id, message_id)
    assert deliver.page(MEMBER_A, 10).messages == (message,)


def test_a_pending_message_has_the_wire_shape_of_its_type() -> None:
    message_id = uuid.uuid4()
    pending = PendingMessage(OutboxMessage(message_id, MEMBER_A, MessageType.ALERT, AT, {"case_id": "c"}), 4)
    assert pending.to_json() == {
        "message_id": str(message_id),
        "position": 4,
        "type": "ALERT",
        "created_at": "2026-11-16T12:00:00Z",
        "payload": {"case_id": "c"},
    }
