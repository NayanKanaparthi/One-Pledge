"""Replay and RebuildProjections over the in-memory store (SPEC 5.2, SPEC_DECISIONS 19).

The rebuild checks the chain first and writes nothing when it is broken; then it rewrites
`members` from the ledger and checks every stored checkpoint against its `CHECKPOINT_SIGNED`.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from onepledge_registry.application.rebuild_projections import RebuildProjections
from onepledge_registry.application.record_genesis import RecordGenesis
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.checkpoint import CheckpointBody
from onepledge_registry.domain.errors import (
    ChainBrokenError,
    ChainProblem,
    ProjectionMismatchError,
    ReplayError,
    ReplayProblem,
)
from onepledge_registry.domain.ledger import EMPTY_HEAD, EventType, HashChain, verify_chain
from onepledge_registry.domain.members import JoinedMember, MemberCredential
from onepledge_registry.domain.replay import replay
from onepledge_registry.infrastructure.signing import Ed25519Signer

if TYPE_CHECKING:
    from conftest import CountingIds, FixedClock, MemoryUnitOfWork

pytestmark = pytest.mark.unit

T0 = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
M1, M2 = str(uuid.UUID(int=11, version=4)), str(uuid.UUID(int=12, version=4))


def recorded(memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds) -> tuple[MemberCredential, ...]:
    """Genesis of two members in `memory`."""
    two = tuple(MemberCredential(m, hashlib.sha256(m.encode()).hexdigest()) for m in (M1, M2))
    sign = SignCheckpoint(Ed25519Signer(secrets.token_bytes(32), "k-1"), ids)
    RecordGenesis(memory, sign, clock).run(two, "e" * 64)
    return two


def replayed(*items: tuple[EventType, dict[str, JsonValue]]) -> list[ReplayError | int]:
    """Replay events built from `items`; the error, or the head seq."""
    chain = HashChain(EMPTY_HEAD)
    events = [chain.append(kind, payload, T0).stored() for kind, payload in items]
    try:
        return [replay(verify_chain(events)).head_seq]
    except ReplayError as error:
        return [error]


def test_the_rebuild_of_a_genesis_ledger_restores_the_members(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds
) -> None:
    recorded(memory, clock, ids)
    memory.state.members = [JoinedMember(M2, 9)]
    report = RebuildProjections(memory).run()
    assert (report.head_seq, report.members, report.checkpoints) == (3, 2, 1)
    assert memory.state.members == [JoinedMember(M1, 1), JoinedMember(M2, 2)]


def test_an_empty_ledger_rebuilds_to_nothing(memory: MemoryUnitOfWork) -> None:
    report = RebuildProjections(memory).run()
    assert (report.head_seq, report.members, report.checkpoints) == (0, 0, 0)


@pytest.mark.parametrize(
    "case",
    [
        ("gap", 2, ChainProblem.SEQ_GAP),
        ("genesis_prev_hash", 1, ChainProblem.GENESIS_PREV_HASH),
        ("payload_hash", 2, ChainProblem.PAYLOAD_HASH),
    ],
)
def test_a_broken_chain_stops_the_rebuild_and_nothing_is_written(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds, case: tuple[str, int, ChainProblem]
) -> None:
    damage, seq, problem = case
    recorded(memory, clock, ids)
    stored = [event.stored() for event in memory.state.events]
    if damage == "gap":
        del stored[1]
    elif damage == "genesis_prev_hash":
        stored[0] = replace(stored[0], prev_hash="a" * 64)
    else:
        stored[1] = replace(stored[1], payload_hash="b" * 64)
    memory.state.stored_events = stored
    memory.state.members = []
    with pytest.raises(ChainBrokenError) as raised:
        RebuildProjections(memory).run()
    assert (raised.value.seq, raised.value.problem) == (seq, problem)
    assert memory.state.members == []
    assert memory.commits == 1


@pytest.mark.parametrize("change", ["head_hash", "last_event_seq", "missing", "extra"])
def test_a_checkpoint_row_that_disagrees_with_the_ledger_is_named(
    memory: MemoryUnitOfWork, clock: FixedClock, ids: CountingIds, change: str
) -> None:
    recorded(memory, clock, ids)
    checkpoint = memory.state.checkpoints[0]
    body = checkpoint.body
    if change == "head_hash":
        memory.state.checkpoints[0] = replace(checkpoint, body=replace(body, head_hash="c" * 64))
    elif change == "last_event_seq":
        memory.state.checkpoints[0] = replace(checkpoint, body=replace(body, last_event_seq=1))
    elif change == "missing":
        memory.state.checkpoints = []
    else:
        memory.state.checkpoints.append(
            replace(checkpoint, body=CheckpointBody(2, 3, "d" * 64, body.signed_at))
        )
    members_before = list(memory.state.members)
    with pytest.raises(ProjectionMismatchError) as raised:
        RebuildProjections(memory).run()
    assert raised.value.key == (2 if change == "extra" else 1)
    assert raised.value.table == "checkpoints"
    assert memory.state.members == members_before


def test_replay_reads_members_and_checkpoints() -> None:
    chain = HashChain(EMPTY_HEAD)
    first = chain.append(EventType.MEMBER_JOINED, {"member_id": M1}, T0)
    payload: dict[str, JsonValue] = {"checkpoint_seq": 1, "last_event_seq": 1, "head_hash": first.event_hash}
    second = chain.append(EventType.CHECKPOINT_SIGNED, payload, T0)
    state = replay(verify_chain([first.stored(), second.stored()]))
    assert state.members == (JoinedMember(M1, 1),)
    assert [(c.checkpoint_seq, c.last_event_seq, c.head_hash, c.recorded_seq) for c in state.checkpoints] == [
        (1, 1, first.event_hash, 2)
    ]


@pytest.mark.parametrize(
    "payload",
    [{"member_id": "not-a-uuid"}, {"member_id": M1, "extra": 1}, {"member_id": M1.upper()}, {}],
)
def test_a_member_joined_payload_of_another_shape_cannot_be_replayed(payload: dict[str, JsonValue]) -> None:
    [error] = replayed((EventType.MEMBER_JOINED, payload))
    assert isinstance(error, ReplayError) and (error.seq, error.problem) == (1, ReplayProblem.PAYLOAD_SHAPE)


def test_a_member_cannot_join_twice() -> None:
    [error] = replayed(
        (EventType.MEMBER_JOINED, {"member_id": M1}), (EventType.MEMBER_JOINED, {"member_id": M1})
    )
    assert isinstance(error, ReplayError) and (error.seq, error.problem) == (2, ReplayProblem.MEMBER_REPEATED)


@pytest.mark.parametrize(
    ("payload", "problem"),
    [
        ({"checkpoint_seq": 2, "last_event_seq": 1}, ReplayProblem.CHECKPOINT_SEQ),
        ({"checkpoint_seq": 1, "last_event_seq": 5}, ReplayProblem.CHECKPOINT_HEAD),
        ({"checkpoint_seq": True, "last_event_seq": 1}, ReplayProblem.PAYLOAD_SHAPE),
        ({"checkpoint_seq": 1}, ReplayProblem.PAYLOAD_SHAPE),
    ],
)
def test_a_checkpoint_event_must_follow_the_last_and_name_a_real_head(
    payload: dict[str, JsonValue], problem: ReplayProblem
) -> None:
    chain = HashChain(EMPTY_HEAD)
    first = chain.append(EventType.MEMBER_JOINED, {"member_id": M1}, T0)
    full: dict[str, JsonValue] = {**payload}
    if "last_event_seq" in payload:
        full["head_hash"] = first.event_hash
    second = chain.append(EventType.CHECKPOINT_SIGNED, full, T0)
    with pytest.raises(ReplayError) as raised:
        replay(verify_chain([first.stored(), second.stored()]))
    assert (raised.value.seq, raised.value.problem) == (2, problem)


def test_a_checkpoint_naming_the_wrong_head_hash_cannot_be_replayed() -> None:
    payload: dict[str, JsonValue] = {"checkpoint_seq": 1, "last_event_seq": 1, "head_hash": "e" * 64}
    [error] = replayed((EventType.MEMBER_JOINED, {"member_id": M1}), (EventType.CHECKPOINT_SIGNED, payload))
    assert isinstance(error, ReplayError) and error.problem is ReplayProblem.CHECKPOINT_HEAD


def test_key_rotated_is_reserved_and_refused_by_seq() -> None:
    [error] = replayed((EventType.MEMBER_JOINED, {"member_id": M1}), (EventType.KEY_ROTATED, {"anything": 1}))
    assert isinstance(error, ReplayError) and (error.seq, error.problem) == (2, ReplayProblem.NOT_REPLAYED)
    assert error.sentence == (
        "The ledger cannot be replayed at seq 2: "
        "this version of the registry does not replay events of this type."
    )


@pytest.mark.parametrize(
    "event_type", [t for t in EventType if t not in (EventType.MEMBER_JOINED, EventType.KEY_ROTATED)]
)
def test_an_event_of_a_written_type_with_another_payload_shape_is_refused_by_seq(
    event_type: EventType,
) -> None:
    [error] = replayed((EventType.MEMBER_JOINED, {"member_id": M1}), (event_type, {"anything": 1}))
    assert isinstance(error, ReplayError) and (error.seq, error.problem) == (2, ReplayProblem.PAYLOAD_SHAPE)
