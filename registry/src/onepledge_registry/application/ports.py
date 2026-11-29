"""What the registry's use cases need from outside: a clock, ids, a signer and a unit of work.

A unit of work is one database transaction that holds the ledger's write lock from its first
statement to its commit, so the head it reads is the head it appends to. An exception inside it
rolls everything back.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.ledger import ChainHead, LedgerEvent, StoredEvent
from onepledge_registry.domain.members import JoinedMember, MemberCredential
from onepledge_registry.domain.outbox import OutboxMessage
from onepledge_registry.domain.replay import CheckpointReference


class Clock(Protocol):
    """The current time, timezone aware."""

    def now(self) -> datetime:
        """The current time."""
        ...


class IdSource(Protocol):
    """New random identifiers."""

    def new_id(self) -> uuid.UUID:
        """A new UUID version 4."""
        ...


class CheckpointSigner(Protocol):
    """Signs the canonical JSON of a body with the registry's Ed25519 key."""

    @property
    def key_id(self) -> str:
        """The id of the signing key, `signing_key_id` on the wire."""
        ...

    def sign(self, body: JsonValue) -> str:
        """Standard base64 of the signature over the canonical bytes of `body`."""
        ...


class RegistryTransaction(Protocol):
    """The statements of one unit of work."""

    def head(self) -> ChainHead:
        """The newest event's seq and hash, or the empty head."""
        ...

    def append(self, event: LedgerEvent) -> None:
        """Insert one event. It must extend the head."""
        ...

    def events(self) -> Iterable[StoredEvent]:
        """Every stored event, by seq ascending."""
        ...

    def joined_member_ids(self) -> tuple[str, ...]:
        """The member ids of the ledger's `MEMBER_JOINED` events, by seq."""
        ...

    def member_ids(self) -> tuple[str, ...]:
        """The member ids of the `members` table, by joined seq."""
        ...

    def add_member(self, member: JoinedMember) -> None:
        """Insert one `members` row."""
        ...

    def replace_members(self, members: Sequence[JoinedMember]) -> None:
        """Make the `members` table hold exactly these rows."""
        ...

    def last_checkpoint_seq(self) -> int:
        """The highest stored `checkpoint_seq`, 0 when none is stored."""
        ...

    def add_checkpoint(self, checkpoint: SignedCheckpoint) -> None:
        """Insert one `checkpoints` row."""
        ...

    def stored_checkpoints(self) -> tuple[CheckpointReference, ...]:
        """What each `checkpoints` row says (its `recorded_seq` is 0: the row does not store it)."""
        ...

    def enqueue(self, message: OutboxMessage) -> int:
        """Queue one message at its member's next position and return the position."""
        ...

    def set_credentials(self, members: Sequence[MemberCredential]) -> int:
        """Make the active `api_credentials` equal to these key hashes; return how many are active."""
        ...


class UnitOfWork(Protocol):
    """Opens transactions on the registry database."""

    def begin(self) -> AbstractContextManager[RegistryTransaction]:
        """One transaction holding the ledger's write lock. Commits on a clean exit."""
        ...
