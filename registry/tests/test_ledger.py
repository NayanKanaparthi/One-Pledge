"""The hash chain and its check, in the domain (no database).

The hand-built event of `contracts/examples/vectors/signatures.json` must give the vector's bytes
and hashes exactly, which is the canonical JSON paragraph of `registry.yaml` (WP4 "Test against
Nayan"). The chain check fails at the first broken seq for each WP4 edge case.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from onepledge_registry.domain.canonical_json import (
    JsonValue,
    NotCanonicalError,
    canonical_json,
    parse_object,
)
from onepledge_registry.domain.errors import ChainBrokenError, ChainProblem
from onepledge_registry.domain.ledger import (
    EMPTY_HEAD,
    GENESIS_HASH,
    EventType,
    HashChain,
    StoredEvent,
    event_hash_of,
    payload_hash_of,
    stored_event_hash,
    verify_chain,
    whole_second,
    wire_time,
)

pytestmark = pytest.mark.unit

REPOSITORY = Path(__file__).resolve().parents[2]
VECTOR = json.loads((REPOSITORY / "contracts/examples/vectors/signatures.json").read_text(encoding="utf-8"))
HEADERS = json.loads(
    (REPOSITORY / "contracts/examples/registry/ledger_events.headers.response.json").read_text(
        encoding="utf-8"
    )
)
T0 = datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)


def canonical(value: JsonValue) -> str:
    """Canonical JSON text, computed with the contract's own sentence of Python, not the code under test."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def test_the_hand_built_event_gives_the_bytes_and_hashes_of_the_signature_vector() -> None:
    vector = VECTOR["ledger_event"]
    payload = vector["payload"]
    assert canonical_json(payload).decode("utf-8") == vector["canonical_payload_utf8"]
    assert payload_hash_of(payload) == vector["payload_hash"]
    assert payload_hash_of(payload) == hashlib.sha256(vector["canonical_payload_utf8"].encode()).hexdigest()
    first = HEADERS["events"][0]
    recorded_at = datetime.fromisoformat(first["recorded_at"])
    header = {
        "event_type": first["event_type"],
        "payload_hash": vector["payload_hash"],
        "prev_hash": GENESIS_HASH,
        "recorded_at": wire_time(recorded_at),
        "schema_version": 1,
        "seq": vector["seq"],
    }
    assert canonical(header) == vector["canonical_header_utf8"]
    assert (
        event_hash_of(1, "MEMBER_JOINED", vector["payload_hash"], GENESIS_HASH, recorded_at)
        == vector["event_hash"]
    )
    event = HashChain(EMPTY_HEAD).append(EventType.MEMBER_JOINED, payload, recorded_at)
    assert (event.seq, event.payload_hash, event.prev_hash, event.event_hash) == (
        1,
        vector["payload_hash"],
        first["prev_hash"],
        first["event_hash"],
    )


def test_the_example_header_chain_links_each_event_to_the_previous_one() -> None:
    previous = GENESIS_HASH
    for header in HEADERS["events"]:
        assert header["prev_hash"] == previous
        recomputed = event_hash_of(
            header["seq"],
            header["event_type"],
            header["payload_hash"],
            header["prev_hash"],
            datetime.fromisoformat(header["recorded_at"]),
        )
        assert recomputed == header["event_hash"]
        previous = header["event_hash"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"b": 1, "a": [True, None, "x"]}, '{"a":[true,null,"x"],"b":1}'),
        ({"name": "Zoë"}, '{"name":"Zoë"}'),
        ({"nested": {"z": 0, "y": -1}}, '{"nested":{"y":-1,"z":0}}'),
    ],
)
def test_canonical_json_sorts_keys_drops_spaces_and_keeps_non_ascii(value: JsonValue, expected: str) -> None:
    assert canonical_json(value).decode("utf-8") == expected
    assert canonical_json(value).decode("utf-8") == canonical(value)


@pytest.mark.parametrize("value", [{"amount": 1.5}, [0.0], {"n": float("nan")}])
def test_canonical_json_refuses_a_float(value: JsonValue) -> None:
    with pytest.raises(NotCanonicalError):
        canonical_json(value)


@pytest.mark.parametrize("text", ["[1]", "not json", '{"a": NaN}', '{"a": 1.0}', '"text"'])
def test_a_stored_payload_must_read_back_as_an_object_of_integers(text: str) -> None:
    with pytest.raises(NotCanonicalError):
        parse_object(text)


@given(st.dictionaries(st.text(max_size=8), st.integers() | st.text(max_size=8) | st.booleans(), max_size=6))
def test_canonical_json_is_the_contract_sentence_for_any_object(value: dict[str, JsonValue]) -> None:
    assert canonical_json(value).decode("utf-8") == canonical(value)


def test_ledger_times_are_whole_seconds_in_utc_with_a_z() -> None:
    moment = datetime(2026, 11, 16, 13, 0, 5, 999_999, tzinfo=UTC).astimezone()
    assert wire_time(moment) == "2026-11-16T13:00:05Z"
    assert whole_second(moment) == datetime(2026, 11, 16, 13, 0, 5, tzinfo=UTC)
    with pytest.raises(ValueError, match="timezone aware"):
        whole_second(datetime(2026, 11, 16))


def chain(count: int) -> list[StoredEvent]:
    """`count` correctly chained stored events."""
    hashes = HashChain(EMPTY_HEAD)
    events = [
        hashes.append(EventType.MEMBER_JOINED, {"member_id": f"m{index}"}, T0 + timedelta(seconds=index))
        for index in range(count)
    ]
    return [event.stored() for event in events]


def test_an_empty_ledger_and_a_correct_chain_verify() -> None:
    assert verify_chain([]) == ()
    verified = verify_chain(chain(4))
    assert [event.seq for event in verified] == [1, 2, 3, 4]
    assert verified[0].payload == {"member_id": "m0"}
    assert all(event.event_type is EventType.MEMBER_JOINED for event in verified)


def test_each_event_links_to_the_previous_hash_and_seq_1_to_64_zeros() -> None:
    events = chain(3)
    assert events[0].prev_hash == "0" * 64
    assert [event.prev_hash for event in events[1:]] == [event.event_hash for event in events[:-1]]


def test_a_gap_in_seq_fails_at_the_missing_seq() -> None:
    events = chain(4)
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain([events[0], events[2], events[3]])
    assert (raised.value.seq, raised.value.problem) == (2, ChainProblem.SEQ_GAP)
    assert (
        raised.value.sentence
        == "The ledger chain is broken at seq 2: no event has this seq, so seq has a gap."
    )


def test_a_ledger_that_does_not_start_at_seq_1_fails_at_seq_1() -> None:
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain(chain(3)[1:])
    assert (raised.value.seq, raised.value.problem) == (1, ChainProblem.SEQ_GAP)


def test_a_prev_hash_of_seq_1_other_than_64_zeros_fails() -> None:
    events = chain(2)
    first = events[0]
    forged_prev = "1" + "0" * 63
    rehashed = replace(
        first,
        prev_hash=forged_prev,
        event_hash=event_hash_of(1, first.event_type, first.payload_hash, forged_prev, first.recorded_at),
    )
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain([rehashed, events[1]])
    assert (raised.value.seq, raised.value.problem) == (1, ChainProblem.GENESIS_PREV_HASH)
    assert "prev_hash of seq 1 is not 64 zeros" in raised.value.sentence


def test_a_payload_hash_that_does_not_match_the_payload_fails_at_that_seq() -> None:
    events = chain(4)
    flipped = ("1" if events[2].payload_hash[0] == "0" else "0") + events[2].payload_hash[1:]
    events[2] = replace(events[2], payload_hash=flipped)
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain(events)
    assert (raised.value.seq, raised.value.problem) == (3, ChainProblem.PAYLOAD_HASH)


def test_a_payload_edited_without_its_hash_fails_at_that_seq() -> None:
    events = chain(3)
    events[1] = replace(events[1], payload_text='{"member_id":"someone else"}')
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain(events)
    assert (raised.value.seq, raised.value.problem) == (2, ChainProblem.PAYLOAD_HASH)


def test_a_payload_that_is_not_an_object_fails_as_a_payload_hash_problem() -> None:
    events = chain(1)
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain([replace(events[0], payload_text="[]")])
    assert raised.value.problem is ChainProblem.PAYLOAD_HASH


def test_a_rewritten_payload_with_recomputed_hashes_breaks_the_next_link() -> None:
    events = chain(3)
    payload = {"member_id": "forged"}
    middle = events[1]
    payload_hash = payload_hash_of(payload)
    event_hash = event_hash_of(2, middle.event_type, payload_hash, middle.prev_hash, middle.recorded_at)
    events[1] = replace(
        middle, payload_text=canonical(payload), payload_hash=payload_hash, event_hash=event_hash
    )
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain(events)
    assert (raised.value.seq, raised.value.problem) == (3, ChainProblem.PREV_HASH)


HEADER_CHANGES: tuple[Callable[[StoredEvent], StoredEvent], ...] = (
    lambda event: replace(event, recorded_at=T0 + timedelta(days=1)),
    lambda event: replace(event, event_type="CHECKPOINT_SIGNED"),
    lambda event: replace(event, event_hash="f" * 64),
)


@pytest.mark.parametrize("change", HEADER_CHANGES)
def test_a_header_field_changed_without_its_event_hash_fails(
    change: Callable[[StoredEvent], StoredEvent],
) -> None:
    events = chain(2)
    events[0] = change(events[0])
    with pytest.raises(ChainBrokenError) as raised:
        verify_chain(events[:1])
    assert (raised.value.seq, raised.value.problem) == (1, ChainProblem.EVENT_HASH)


def test_an_unknown_event_type_or_schema_version_fails_even_when_rehashed() -> None:
    first = chain(1)[0]
    for change, problem in (
        ({"event_type": "INVENTED"}, ChainProblem.EVENT_TYPE),
        ({"schema_version": 2}, ChainProblem.SCHEMA_VERSION),
    ):
        changed = replace(first, **change)
        rehashed = replace(changed, event_hash=stored_event_hash(changed))
        with pytest.raises(ChainBrokenError) as raised:
            verify_chain([rehashed])
        assert raised.value.problem is problem
