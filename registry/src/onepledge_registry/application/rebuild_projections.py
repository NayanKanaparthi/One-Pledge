"""RebuildProjections: check the chain, then rebuild what the ledger derives (SPEC 5.2, SPEC_DECISIONS 19).

In one transaction holding the ledger's write lock:

1. Every stored event is checked from seq 1 (`verify_chain`). A gap in `seq`, a `prev_hash` of
   seq 1 other than 64 zeros, a broken link, or a `payload_hash` or `event_hash` that does not
   recompute stops the rebuild at that seq with ChainBrokenError, and nothing is written.
2. The verified events are replayed (`replay`).
3. Each `checkpoints` row must say what its `CHECKPOINT_SIGNED` event says (`checkpoint_seq`,
   `last_event_seq`, `head_hash`), with no row missing and none extra, or ProjectionMismatchError.
   The row is checked, not rewritten: its signature is not in the ledger.
4. `members` is rewritten from the `MEMBER_JOINED` events.
"""

from __future__ import annotations

from dataclasses import dataclass

from onepledge_registry.application.ports import UnitOfWork
from onepledge_registry.domain.errors import ProjectionMismatchError
from onepledge_registry.domain.ledger import verify_chain
from onepledge_registry.domain.replay import CheckpointReference, replay


@dataclass(frozen=True)
class RebuildReport:
    """What the rebuild read and reproduced."""

    head_seq: int
    members: int
    checkpoints: int


def _numbers(reference: CheckpointReference) -> tuple[int, int, str]:
    return reference.checkpoint_seq, reference.last_event_seq, reference.head_hash


class RebuildProjections:
    """Rebuilds the ledger-derived tables of the registry."""

    def __init__(self, unit_of_work: UnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    def run(self) -> RebuildReport:
        """Check, replay, compare and rewrite, all or nothing."""
        with self._unit_of_work.begin() as transaction:
            state = replay(verify_chain(transaction.events()))
            ledger = {reference.checkpoint_seq: _numbers(reference) for reference in state.checkpoints}
            stored = {
                reference.checkpoint_seq: _numbers(reference)
                for reference in transaction.stored_checkpoints()
            }
            for checkpoint_seq in sorted(ledger.keys() | stored.keys()):
                if ledger.get(checkpoint_seq) != stored.get(checkpoint_seq):
                    raise ProjectionMismatchError("checkpoints", checkpoint_seq)
            transaction.replace_members(state.members)
        return RebuildReport(state.head_seq, len(state.members), len(state.checkpoints))
