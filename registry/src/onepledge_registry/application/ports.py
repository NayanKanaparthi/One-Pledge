"""What the registry's use cases need from outside: a clock, ids, a signer, credentials, units of work.

A unit of work is one database transaction that holds the ledger's write lock (an advisory lock)
from its first statement to its commit, so the head it reads is the head it appends to and two
submissions are decided one after the other. An exception inside it rolls everything back. Each
use case names the narrowest transaction it needs.

The reads and the acknowledgement of the delivery routes (`SignedRecords`, `OutboxRecords`) append
nothing to the ledger, so they do not take its write lock.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.cases import ConflictCase
from onepledge_registry.domain.certificate import SignedCertificate
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.ledger import ChainHead, LedgerEvent, StoredEvent
from onepledge_registry.domain.locks import PledgeLock
from onepledge_registry.domain.members import JoinedMember, MemberCredential
from onepledge_registry.domain.outbox import OutboxMessage, PendingMessage
from onepledge_registry.domain.replay import (
    CertificateReference,
    CheckpointReference,
    MatchCandidate,
    ReplayedLedger,
)
from onepledge_registry.domain.tokens import CaseStatus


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


class CredentialDirectory(Protocol):
    """`api_credentials`, looked up by the SHA-256 of a presented key."""

    def member_for(self, key_sha256: str) -> str | None:
        """The member id of an active credential, or None."""
        ...


class SignedRecords(Protocol):
    """The stored certificates and checkpoints, read as they were signed."""

    def certificate(self, certificate_id: str) -> SignedCertificate | None:
        """The certificate with this id, if any."""
        ...

    def latest_checkpoint(self) -> SignedCheckpoint | None:
        """The checkpoint with the highest `checkpoint_seq`, if any."""
        ...


class OutboxRecords(Protocol):
    """One member's queued messages and their acknowledgements."""

    def waiting(self, member_id: str, count: int) -> tuple[PendingMessage, ...]:
        """At most `count` unacknowledged messages of the member, by position ascending."""
        ...

    def acknowledge(self, member_id: str, message_id: str, at: datetime) -> bool:
        """Acknowledge the member's message at `at` unless already done; False when it is not the member's."""
        ...


class LedgerTransaction(Protocol):
    """What appending events and signing a checkpoint need."""

    def head(self) -> ChainHead:
        """The newest event's seq and hash, or the empty head."""
        ...

    def append(self, event: LedgerEvent) -> None:
        """Insert one event. It must extend the head."""
        ...

    def member_ids(self) -> tuple[str, ...]:
        """The member ids of the `members` table, by joined seq."""
        ...

    def last_checkpoint_seq(self) -> int:
        """The highest stored `checkpoint_seq`, 0 when none is stored."""
        ...

    def add_checkpoint(self, checkpoint: SignedCheckpoint) -> None:
        """Insert one `checkpoints` row."""
        ...

    def enqueue(self, message: OutboxMessage) -> int:
        """Queue one message at its member's next position and return the position."""
        ...


class GenesisTransaction(LedgerTransaction, Protocol):
    """What `db migrate`'s genesis needs."""

    def joined_member_ids(self) -> tuple[str, ...]:
        """The member ids of the ledger's `MEMBER_JOINED` events, by seq."""
        ...

    def add_member(self, member: JoinedMember) -> None:
        """Insert one `members` row."""
        ...

    def set_credentials(self, members: Sequence[MemberCredential]) -> int:
        """Make the active `api_credentials` equal to these key hashes; return how many are active."""
        ...


class RebuildTransaction(Protocol):
    """What `db rebuild` needs."""

    def events(self) -> Iterable[StoredEvent]:
        """Every stored event, by seq ascending."""
        ...

    def stored_checkpoints(self) -> tuple[CheckpointReference, ...]:
        """What each `checkpoints` row says (its `recorded_seq` is 0: the row does not store it)."""
        ...

    def stored_certificates(self) -> tuple[CertificateReference, ...]:
        """What each `certificates` row says about its ledger event."""
        ...

    def replace_projections(self, state: ReplayedLedger) -> None:
        """Make members, locks, field tokens, candidates and cases equal to the replayed state."""
        ...


@dataclass(frozen=True)
class StoredSubmission:
    """A first response kept for its idempotency key."""

    body_sha256: str
    response: bytes


@dataclass(frozen=True)
class SubmissionRecord:
    """What `submissions` keeps of one decided submission."""

    submission_id: str
    member_id: str
    idempotency_key: str
    body_sha256: str
    response: bytes
    received_at: datetime
    kind: str
    item_count: int


class SubmissionTransaction(LedgerTransaction, Protocol):
    """What deciding one submission needs."""

    def stored_submission(self, member_id: str, idempotency_key: str) -> StoredSubmission | None:
        """The stored response of this member's key, if any."""
        ...

    def items_counted(self, member_id: str, start: datetime, end: datetime) -> int:
        """BACK_BOOK and PLEDGE items of the member's submissions received in [start, end)."""
        ...

    def add_submission(self, record: SubmissionRecord) -> None:
        """Insert one `submissions` row."""
        ...

    def lock_on(self, asset_token: str) -> PledgeLock | None:
        """The active lock on an asset token, if any."""
        ...

    def locks_with_borrower(self, borrower_token: str) -> tuple[PledgeLock, ...]:
        """Active locks whose BORROWER token is this one, oldest first."""
        ...

    def add_lock(self, lock: PledgeLock) -> None:
        """Insert one active lock and its field tokens."""
        ...

    def release_lock(self, lock_id: str, released_seq: int) -> None:
        """Mark a lock released at this seq."""
        ...

    def open_case_for(
        self, claimant_member_id: str, claimant_asset_token: str, lock_id: str
    ) -> ConflictCase | None:
        """The OPEN case of this claimant member and asset token against this lock, if any."""
        ...

    def open_cases_on(self, lock_id: str) -> tuple[ConflictCase, ...]:
        """OPEN cases against one lock, oldest first."""
        ...

    def is_exempt(self, claimant_asset_token: str, lock_id: str) -> bool:
        """Whether a case of this pair was cleared `CLEARED_DATA_ERROR`."""
        ...

    def add_candidate(self, candidate: MatchCandidate) -> None:
        """Insert one `match_candidates` row."""
        ...

    def add_case(self, case: ConflictCase) -> None:
        """Insert one OPEN case."""
        ...

    def resolve_case(self, case_id: str, status: CaseStatus, resolved_seq: int) -> None:
        """Close one case at this seq."""
        ...

    def add_certificate(self, certificate: SignedCertificate) -> None:
        """Insert one `certificates` row."""
        ...


class UnitOfWork[T](Protocol):
    """Opens transactions on the registry database."""

    def begin(self) -> AbstractContextManager[T]:
        """One transaction holding the ledger's write lock. Commits on a clean exit."""
        ...
