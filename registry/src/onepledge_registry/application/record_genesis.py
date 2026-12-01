"""RecordGenesis: the ledger's first events, written once by `db migrate` (SPEC 5.1, SPEC_DECISIONS 18).

On an empty ledger, in one transaction: one `MEMBER_JOINED` `{"member_id": ...}` per configured
member, in list order, then checkpoint 1 over that head, its `CHECKPOINT_SIGNED` event and one
`CHECKPOINT` message per member. With two members that is seq 1 and 2, checkpoint 1 with
`last_event_seq` 2, and seq 3 (the double, `double.py` lines 125 to 127). Every event of the
genesis carries the same whole-second time.

On a ledger that already holds events nothing is appended. The configured members must be the
ledger's members, otherwise MemberListChangedError and nothing is written (SPEC_DECISIONS 20).
Either way `api_credentials` is then made equal to the configured key hashes: the members' and the
auditor's (SPEC_DECISIONS 27).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from onepledge_registry.application.ports import Clock, GenesisTransaction, UnitOfWork
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.errors import MemberListChangedError
from onepledge_registry.domain.ledger import EventType, HashChain, whole_second
from onepledge_registry.domain.members import JoinedMember, MemberCredential, member_joined_payload


@dataclass(frozen=True)
class GenesisOutcome:
    """What `db migrate` recorded."""

    head_seq: int
    members_joined: int
    checkpoint: SignedCheckpoint | None
    active_credentials: int  # member credentials; the auditor's one credential is not counted

    @property
    def recorded(self) -> bool:
        """Whether this run wrote the genesis events."""
        return self.checkpoint is not None


class RecordGenesis:
    """Writes the genesis events on an empty ledger and keeps the member credentials current."""

    def __init__(
        self, unit_of_work: UnitOfWork[GenesisTransaction], sign_checkpoint: SignCheckpoint, clock: Clock
    ) -> None:
        self._unit_of_work = unit_of_work
        self._sign_checkpoint = sign_checkpoint
        self._clock = clock

    def run(self, members: Sequence[MemberCredential], auditor_key_sha256: str) -> GenesisOutcome:
        """Record genesis if the ledger is empty, then the credentials, in one transaction."""
        if not members:
            raise ValueError("the registry needs at least one member")
        with self._unit_of_work.begin() as transaction:
            head = transaction.head()
            checkpoint: SignedCheckpoint | None = None
            if head.seq == 0:
                chain = HashChain(head)
                now = whole_second(self._clock.now())
                for member in members:
                    event = chain.append(
                        EventType.MEMBER_JOINED, member_joined_payload(member.member_id), now
                    )
                    transaction.append(event)
                    transaction.add_member(JoinedMember(member.member_id, event.seq))
                checkpoint = self._sign_checkpoint.within(transaction, chain, now)
                head = chain.head
            elif set(transaction.joined_member_ids()) != {member.member_id for member in members}:
                raise MemberListChangedError
            active = transaction.set_credentials(members, auditor_key_sha256)
        joined = len(members) if checkpoint is not None else 0
        return GenesisOutcome(head.seq, joined, checkpoint, active)
