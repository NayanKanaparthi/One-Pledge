"""RebuildProjections: check the chain, then rebuild what the ledger derives (SPEC 5.2, SPEC_DECISIONS 19).

In one transaction holding the ledger's write lock:

1. Every stored event is checked from seq 1 (`verify_chain`). A gap in `seq`, a `prev_hash` of
   seq 1 other than 64 zeros, a broken link, or a `payload_hash` or `event_hash` that does not
   recompute stops the rebuild at that seq with ChainBrokenError, and nothing is written.
2. The verified events are replayed (`replay`).
3. Each `checkpoints` row must say what its `CHECKPOINT_SIGNED` event says (`checkpoint_seq`,
   `last_event_seq`, `head_hash`), and each `certificates` row what its `CERTIFICATE_ISSUED` event
   says (member, submission, `body_hash`, `as_of_seq`), with no row missing and none extra, or
   ProjectionMismatchError. These rows are checked, not rewritten: signatures are not in the ledger.
4. `members`, `pledge_locks`, `lock_field_tokens`, `match_candidates` and `conflict_cases` are
   rewritten from the events.
"""

from __future__ import annotations

from collections.abc import Hashable, Mapping
from dataclasses import dataclass

from onepledge_registry.application.ports import RebuildTransaction, UnitOfWork
from onepledge_registry.domain.errors import ProjectionMismatchError
from onepledge_registry.domain.ledger import verify_chain
from onepledge_registry.domain.replay import replay


@dataclass(frozen=True)
class RebuildReport:
    """What the rebuild read and reproduced."""

    head_seq: int
    members: int
    checkpoints: int
    active_locks: int = 0
    cases: int = 0
    certificates: int = 0


def _compare(table: str, ledger: Mapping[int, Hashable], stored: Mapping[int, Hashable]) -> None:
    """Every key of either side must carry equal values on both, lowest key first."""
    for key in sorted(ledger.keys() | stored.keys()):
        if ledger.get(key) != stored.get(key):
            raise ProjectionMismatchError(table, key)


class RebuildProjections:
    """Rebuilds the ledger-derived tables of the registry."""

    def __init__(self, unit_of_work: UnitOfWork[RebuildTransaction]) -> None:
        self._unit_of_work = unit_of_work

    def run(self) -> RebuildReport:
        """Check, replay, compare and rewrite, all or nothing."""
        with self._unit_of_work.begin() as transaction:
            state = replay(verify_chain(transaction.events()))
            _compare(
                "checkpoints",
                {c.checkpoint_seq: (c.last_event_seq, c.head_hash) for c in state.checkpoints},
                {c.checkpoint_seq: (c.last_event_seq, c.head_hash) for c in transaction.stored_checkpoints()},
            )
            _compare(
                "certificates",
                {
                    c.as_of_seq: (c.certificate_id, c.member_id, c.submission_id, c.body_hash)
                    for c in state.certificates
                },
                {
                    c.as_of_seq: (c.certificate_id, c.member_id, c.submission_id, c.body_hash)
                    for c in transaction.stored_certificates()
                },
            )
            transaction.replace_projections(state)
        active = sum(1 for lock in state.locks if lock.released_seq is None)
        return RebuildReport(
            state.head_seq,
            len(state.members),
            len(state.checkpoints),
            active,
            len(state.cases),
            len(state.certificates),
        )
