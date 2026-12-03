"""RecordGenesis and SignCheckpoint over the in-memory store: what `db migrate` writes once.

With two members: seq 1 and 2 `MEMBER_JOINED`, checkpoint 1 with `last_event_seq` 2, seq 3
`CHECKPOINT_SIGNED`, one `CHECKPOINT` per member (`double.py` lines 125 to 127). The oracle test
runs layer 1's `RegistryDouble` with the same members, seed and clock and requires the same
events, hashes, checkpoint and signature byte for byte.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import uuid
from datetime import UTC
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from onepledge_registry.application.record_genesis import RecordGenesis
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.domain.canonical_json import canonical_json
from onepledge_registry.domain.errors import MemberListChangedError
from onepledge_registry.domain.ledger import GENESIS_HASH, EventType, verify_chain
from onepledge_registry.domain.members import MemberCredential
from onepledge_registry.domain.outbox import MessageType
from onepledge_registry.infrastructure.signing import Ed25519Signer

from onepledge_contract_fakes.registry.config import RegistryConfig
from onepledge_contract_fakes.registry.double import RegistryDouble
from onepledge_contract_fakes.settings import MemberCredential as DoubleMember

if TYPE_CHECKING:
    from conftest import CountingIds, FixedClock, MemoryUnitOfWork

pytestmark = pytest.mark.unit

KEY_ID = "registry-test-1"


class TextIds:
    """The double's id source: string UUIDs from a counter."""

    def __init__(self) -> None:
        self._next = 1

    def new_id(self) -> str:
        """The next id."""
        self._next += 1
        return str(uuid.UUID(int=self._next, version=4))


def members(count: int = 2) -> tuple[MemberCredential, ...]:
    return tuple(
        MemberCredential(str(uuid.uuid4()), hashlib.sha256(secrets.token_bytes(16)).hexdigest())
        for _ in range(count)
    )


AUDITOR = "e" * 64


def genesis(memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds, seed: bytes) -> RecordGenesis:
    return RecordGenesis(memory, SignCheckpoint(Ed25519Signer(seed, KEY_ID), ids), clock)


def test_two_members_give_seq_1_and_2_then_checkpoint_1_and_seq_3(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    two = members(2)
    outcome = genesis(memory, clock, ids, secrets.token_bytes(32)).run(two, AUDITOR)
    events = memory.state.events
    assert [(e.seq, e.event_type) for e in events] == [
        (1, EventType.MEMBER_JOINED),
        (2, EventType.MEMBER_JOINED),
        (3, EventType.CHECKPOINT_SIGNED),
    ]
    assert [dict(e.payload) for e in events[:2]] == [{"member_id": m.member_id} for m in two]
    checkpoint = memory.state.checkpoints[0]
    assert (checkpoint.body.checkpoint_seq, checkpoint.body.last_event_seq) == (1, 2)
    assert checkpoint.body.head_hash == events[1].event_hash
    assert dict(events[2].payload) == {
        "checkpoint_seq": 1,
        "last_event_seq": 2,
        "head_hash": events[1].event_hash,
    }
    assert events[0].prev_hash == GENESIS_HASH
    assert (outcome.recorded, outcome.head_seq, outcome.members_joined, outcome.active_credentials) == (
        True,
        3,
        2,
        2,
    )
    assert [(m.member_id, m.joined_seq) for m in memory.state.members] == [
        (two[0].member_id, 1),
        (two[1].member_id, 2),
    ]
    verify_chain(e.stored() for e in events)


def test_every_genesis_time_is_the_same_whole_second(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    genesis(memory, clock, ids, secrets.token_bytes(32)).run(members(3), AUDITOR)
    second = clock.now().replace(microsecond=0)
    assert {e.recorded_at for e in memory.state.events} == {second}
    assert memory.state.checkpoints[0].body.signed_at == second
    assert {q.message.created_at for q in memory.state.outbox} == {second}
    assert memory.state.checkpoints[0].body.to_json()["signed_at"] == "2026-11-16T12:00:00Z"


def test_the_checkpoint_signature_verifies_over_the_canonical_body(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    seed = secrets.token_bytes(32)
    genesis(memory, clock, ids, seed).run(members(2), AUDITOR)
    signed = memory.state.checkpoints[0]
    public = Ed25519PrivateKey.from_private_bytes(seed).public_key()
    public.verify(base64.b64decode(signed.signature), canonical_json(signed.body.to_json()))
    assert signed.signing_key_id == KEY_ID
    assert len(signed.signature) == 88 and signed.signature.endswith("==")
    assert signed.to_json() == {
        "body": signed.body.to_json(),
        "signature": signed.signature,
        "signing_key_id": KEY_ID,
    }


def test_each_member_gets_one_checkpoint_message_at_position_1(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    three = members(3)
    genesis(memory, clock, ids, secrets.token_bytes(32)).run(three, AUDITOR)
    queued = memory.state.outbox
    assert [(q.message.member_id, q.position, q.message.type) for q in queued] == [
        (m.member_id, 1, MessageType.CHECKPOINT) for m in three
    ]
    assert all(q.message.payload == memory.state.checkpoints[0].to_json() for q in queued)
    assert len({q.message.message_id for q in queued}) == 3


def test_a_second_run_appends_nothing_and_keeps_the_credentials_current(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    seed = secrets.token_bytes(32)
    two = members(2)
    genesis(memory, clock, ids, seed).run(two, AUDITOR)
    before = list(memory.state.events)
    rotated = (two[0], MemberCredential(two[1].member_id, "b" * 64))
    clock.advance(60)
    outcome = genesis(memory, clock, ids, seed).run(tuple(reversed(rotated)), AUDITOR)
    assert memory.state.events == before
    assert (outcome.recorded, outcome.head_seq, outcome.members_joined, outcome.checkpoint) == (
        False,
        3,
        0,
        None,
    )
    assert memory.state.credentials[two[1].api_key_sha256] == (two[1].member_id, False)
    assert memory.state.credentials["b" * 64] == (two[1].member_id, True)
    assert memory.state.credentials[AUDITOR] == (None, True)


@pytest.mark.parametrize("change", ["added", "removed", "replaced"])
def test_a_changed_member_list_is_refused_and_nothing_is_written(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds, change: str
) -> None:
    seed = secrets.token_bytes(32)
    two = members(2)
    genesis(memory, clock, ids, seed).run(two, AUDITOR)
    state = memory.state
    changed = {"added": (*two, *members(1)), "removed": two[:1], "replaced": (two[0], *members(1))}[change]
    with pytest.raises(MemberListChangedError) as raised:
        genesis(memory, clock, ids, seed).run(changed, AUDITOR)
    assert memory.state is state
    assert "Nothing was written" in raised.value.sentence


def test_no_member_is_refused_before_anything_is_written(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    with pytest.raises(ValueError, match="at least one member"):
        genesis(memory, clock, ids, secrets.token_bytes(32)).run((), AUDITOR)
    assert memory.commits == 0


def test_genesis_matches_the_registry_double_byte_for_byte(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    seed = secrets.token_bytes(32)
    whole = clock.now().replace(microsecond=0)
    clock = type(clock)(whole)
    two = members(2)
    double = RegistryDouble(
        RegistryConfig(
            members=tuple(DoubleMember(m.member_id, m.api_key_sha256) for m in two),
            signing_seed=seed,
            signing_key_id=KEY_ID,
            auditor_key_sha256="f" * 64,
        ),
        clock,
        TextIds(),
    )
    genesis(memory, clock, ids, seed).run(two, AUDITOR)
    dump = double.test_controls.dump()
    ours = [
        {
            "seq": e.seq,
            "event_type": e.event_type.value,
            "payload_hash": e.payload_hash,
            "prev_hash": e.prev_hash,
            "event_hash": e.event_hash,
            "recorded_at": e.recorded_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "schema_version": e.schema_version,
            "payload": dict(e.payload),
        }
        for e in memory.state.events
    ]
    assert ours == dump["events"]
    assert [c.to_json() for c in memory.state.checkpoints] == dump["checkpoints"]
    for member in two:
        messages = double.outbox(member.member_id, 10)["messages"]
        assert isinstance(messages, list) and len(messages) == 1
        theirs = messages[0]
        assert isinstance(theirs, dict)
        mine = next(q for q in memory.state.outbox if q.message.member_id == member.member_id)
        assert (theirs["payload"], theirs["position"], theirs["type"]) == (
            mine.message.payload,
            mine.position,
            "CHECKPOINT",
        )
