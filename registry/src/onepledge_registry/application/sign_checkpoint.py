"""SignCheckpoint: sign the head, append `CHECKPOINT_SIGNED`, send the checkpoint to every member.

The order is the double's (`Publisher.checkpoint`): the body covers the head as it is before
the `CHECKPOINT_SIGNED` event, then that event is appended, then one `CHECKPOINT` message per
member, in the members' join order. It runs inside the caller's unit of work.
"""

from __future__ import annotations

from datetime import datetime

from onepledge_registry.application.ports import CheckpointSigner, IdSource, RegistryTransaction
from onepledge_registry.domain.checkpoint import CheckpointBody, SignedCheckpoint
from onepledge_registry.domain.ledger import EventType, HashChain, whole_second
from onepledge_registry.domain.outbox import MessageType, OutboxMessage


class SignCheckpoint:
    """Signs checkpoints with one key and fans them out to the members."""

    def __init__(self, signer: CheckpointSigner, ids: IdSource) -> None:
        self._signer = signer
        self._ids = ids

    def within(self, transaction: RegistryTransaction, chain: HashChain, now: datetime) -> SignedCheckpoint:
        """Sign checkpoint n+1 over `chain`'s head and record it in `transaction`, all at one whole second."""
        now = whole_second(now)
        body = CheckpointBody.over(chain.head, transaction.last_checkpoint_seq() + 1, now)
        signed = SignedCheckpoint(body, self._signer.sign(body.to_json()), self._signer.key_id)
        transaction.add_checkpoint(signed)
        transaction.append(chain.append(EventType.CHECKPOINT_SIGNED, body.event_payload(), now))
        payload = signed.to_json()
        for member_id in transaction.member_ids():
            transaction.enqueue(
                OutboxMessage(self._ids.new_id(), member_id, MessageType.CHECKPOINT, now, payload)
            )
        return signed
