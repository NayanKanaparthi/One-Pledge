"""Shared fixtures of the registry tests.

Unit tests get the real use cases over an in-memory unit of work (`MemoryUnitOfWork`), which keeps
the same all-or-nothing rule as the SQL one. Integration tests get a real PostgreSQL database per
test (`make_database`), made by the package's own provisioning and migration code and dropped
afterwards with its roles.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import secrets
import uuid
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.ledger import EMPTY_HEAD, ChainHead, LedgerEvent, StoredEvent
from onepledge_registry.domain.members import JoinedMember, MemberCredential
from onepledge_registry.domain.outbox import OutboxMessage
from onepledge_registry.domain.replay import CheckpointReference
from onepledge_registry.infrastructure.db.engines import DatabaseTarget
from onepledge_registry.infrastructure.db.provisioning import DatabaseProvisioner
from sqlalchemy.engine import make_url

from onepledge_testtools.scratch_databases import admin_url, deferred_signals, new_name

START = datetime(2026, 11, 16, 12, 0, 0, 250_000, tzinfo=UTC)
KEY_ID = "registry-test-1"


@pytest.fixture(autouse=True)
def _unit_isolation(enforce_unit_isolation: None) -> None:
    """Every test here marked `unit` has no network, database, child process or file write."""
    del enforce_unit_isolation


class FixedClock:
    """A clock that only moves when told to."""

    def __init__(self, start: datetime = START) -> None:
        self._now = start

    def now(self) -> datetime:
        """The current fixed time."""
        return self._now

    def advance(self, seconds: float) -> None:
        """Move the clock forward."""
        self._now += timedelta(seconds=seconds)


class CountingIds:
    """Repeatable UUIDs from a counter."""

    def __init__(self) -> None:
        self._next = 1

    def new_id(self) -> uuid.UUID:
        """The next identifier."""
        value = self._next
        self._next += 1
        return uuid.UUID(int=value, version=4)


def sha256_hex(text: str) -> str:
    """SHA-256 hex, computed here and not by the code under test."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def new_seed() -> bytes:
    """A fresh Ed25519 seed."""
    return secrets.token_bytes(32)


def new_members(count: int = 2) -> tuple[MemberCredential, ...]:
    """Members with fresh ids and the hashes of fresh keys."""
    return tuple(
        MemberCredential(str(uuid.uuid4()), sha256_hex(secrets.token_urlsafe(32))) for _ in range(count)
    )


@dataclass
class QueuedMessage:
    """An outbox row of the memory store."""

    message: OutboxMessage
    position: int


@dataclass
class MemoryState:
    """Everything the memory store holds."""

    events: list[LedgerEvent] = field(default_factory=list)
    stored_events: list[StoredEvent] | None = None
    members: list[JoinedMember] = field(default_factory=list)
    checkpoints: list[SignedCheckpoint] = field(default_factory=list)
    outbox: list[QueuedMessage] = field(default_factory=list)
    credentials: dict[str, tuple[str, bool]] = field(default_factory=dict)


class MemoryTransaction:
    """`RegistryTransaction` over a `MemoryState`."""

    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def head(self) -> ChainHead:
        """The newest event's seq and hash."""
        return (
            ChainHead(self.state.events[-1].seq, self.state.events[-1].event_hash)
            if self.state.events
            else EMPTY_HEAD
        )

    def append(self, event: LedgerEvent) -> None:
        """Append, refusing an event that does not extend the head, as the SQL trigger does."""
        head = self.head()
        assert (event.seq, event.prev_hash) == (head.seq + 1, head.event_hash)
        self.state.events.append(event)

    def events(self) -> Iterable[StoredEvent]:
        """The stored events: `stored_events` when a test planted them, else the appended ones."""
        if self.state.stored_events is not None:
            return list(self.state.stored_events)
        return [event.stored() for event in self.state.events]

    def joined_member_ids(self) -> tuple[str, ...]:
        """Member ids of the MEMBER_JOINED events."""
        return tuple(
            str(e.payload["member_id"]) for e in self.state.events if e.event_type.value == "MEMBER_JOINED"
        )

    def member_ids(self) -> tuple[str, ...]:
        """Member ids of the members rows by joined seq."""
        return tuple(m.member_id for m in sorted(self.state.members, key=lambda m: m.joined_seq))

    def add_member(self, member: JoinedMember) -> None:
        """Add a members row."""
        self.state.members.append(member)

    def replace_members(self, members: Sequence[JoinedMember]) -> None:
        """Replace the members rows."""
        self.state.members = list(members)

    def last_checkpoint_seq(self) -> int:
        """Highest checkpoint seq."""
        return max((c.body.checkpoint_seq for c in self.state.checkpoints), default=0)

    def add_checkpoint(self, checkpoint: SignedCheckpoint) -> None:
        """Add a checkpoints row."""
        self.state.checkpoints.append(checkpoint)

    def stored_checkpoints(self) -> tuple[CheckpointReference, ...]:
        """What the checkpoints rows say."""
        return tuple(
            CheckpointReference(c.body.checkpoint_seq, c.body.last_event_seq, c.body.head_hash, 0)
            for c in self.state.checkpoints
        )

    def enqueue(self, message: OutboxMessage) -> int:
        """Queue at the member's next position."""
        position = 1 + sum(1 for q in self.state.outbox if q.message.member_id == message.member_id)
        self.state.outbox.append(QueuedMessage(message, position))
        return position

    def set_credentials(self, members: Sequence[MemberCredential]) -> int:
        """Switch off unlisted hashes, activate listed ones."""
        listed = {m.api_key_sha256 for m in members}
        for key_hash, (member_id, _active) in list(self.state.credentials.items()):
            if key_hash not in listed:
                self.state.credentials[key_hash] = (member_id, False)
        for member in members:
            self.state.credentials[member.api_key_sha256] = (member.member_id, True)
        return len(members)


class MemoryUnitOfWork:
    """`UnitOfWork` in memory: a transaction works on a copy that replaces the state only on a clean exit."""

    def __init__(self) -> None:
        self.state = MemoryState()
        self.commits = 0

    @contextmanager
    def begin(self) -> Iterator[MemoryTransaction]:
        """All or nothing."""
        working = copy.deepcopy(self.state)
        yield MemoryTransaction(working)
        self.state = working
        self.commits += 1


@dataclass(frozen=True)
class ScratchDatabase:
    """One test database: its URLs, its roles, its members and its signing key."""

    admin_url: str
    owner_url: str
    app_url: str
    target: DatabaseTarget
    members: tuple[MemberCredential, ...]
    seed: bytes

    def environment(self, **extra: str) -> dict[str, str]:
        """The variables the command line reads for this database, on top of PATH."""
        base = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT") if name in os.environ}
        members = [{"member_id": m.member_id, "api_key_sha256": m.api_key_sha256} for m in self.members]
        return {
            **base,
            "PG_ADMIN_URL": self.admin_url,
            "MIGRATION_DATABASE_URL": self.owner_url,
            "DATABASE_URL": self.app_url,
            "REGISTRY_MEMBERS": json.dumps(members),
            "REGISTRY_SIGNING_SEED_B64": base64.b64encode(self.seed).decode("ascii"),
            "REGISTRY_SIGNING_KEY_ID": KEY_ID,
            **extra,
        }

    def _url(self, role: str) -> str:
        return {"owner": self.owner_url, "app": self.app_url}.get(role) or self._admin_database_url()

    def _admin_database_url(self) -> str:
        return (
            make_url(self.admin_url).set(database=self.target.database).render_as_string(hide_password=False)
        )

    def rows(self, statement: str, role: str = "owner") -> list[tuple[Any, ...]]:
        """Every row of a query, run as the owner, the app role or the superuser (`admin`)."""
        with psycopg.connect(self._url(role)) as connection:
            return connection.execute(statement.encode()).fetchall()

    def execute(self, statement: str, role: str = "owner", replica: bool = False) -> None:
        """One statement, committed. `replica` (superuser only) runs it with ordinary triggers off."""
        with psycopg.connect(self._url(role)) as connection:
            if replica:
                connection.execute(b"SET session_replication_role = replica")
            connection.execute(statement.encode())


def new_database(members: int = 2) -> ScratchDatabase:
    """Names, passwords, members and a seed for a fresh database. Nothing is created yet."""
    name = new_name("rg")
    admin = make_url(admin_url())
    server = f"{admin.host or 'localhost'}:{admin.port or 5432}"
    owner_url = f"postgresql://{name}_owner:{secrets.token_hex(12)}@{server}/{name}"
    app_url = f"postgresql://{name}_app:{secrets.token_hex(12)}@{server}/{name}"
    return ScratchDatabase(
        admin_url(),
        owner_url,
        app_url,
        DatabaseTarget.from_urls(owner_url, app_url),
        new_members(members),
        new_seed(),
    )


@pytest.fixture
def make_database() -> Iterator[Callable[..., ScratchDatabase]]:
    """Databases with names reserved; `provision=True` also provisions them. Each is dropped afterwards."""
    made: list[ScratchDatabase] = []

    def build(members: int = 2, provision: bool = True) -> ScratchDatabase:
        database = new_database(members)
        made.append(database)
        if provision:
            with deferred_signals():
                DatabaseProvisioner(database.admin_url).provision(database.target)
        return database

    yield build
    for database in made:
        DatabaseProvisioner(database.admin_url).drop(database.target)


@pytest.fixture
def clock() -> FixedClock:
    """A fixed clock at START, a quarter second past a whole second."""
    return FixedClock()


@pytest.fixture
def ids() -> CountingIds:
    """Repeatable UUIDs."""
    return CountingIds()


@pytest.fixture
def memory() -> MemoryUnitOfWork:
    """An empty in-memory registry store."""
    return MemoryUnitOfWork()
