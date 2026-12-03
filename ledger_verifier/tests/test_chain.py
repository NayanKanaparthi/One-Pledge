"""The chain check alone: every rule of `registry.yaml` "Signatures and hashes", and the contract vectors.

The chains here are built with hashing written out in this file from the contract, not with the
code under test, then broken one rule at a time. The check must name the first broken seq.
"""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from onepledge_ledger_verifier.domain.canonical_json import NotCanonicalError, canonical_json, parse_object
from onepledge_ledger_verifier.domain.chain import body_hash_matches, event_hash_of, first_chain_break
from onepledge_ledger_verifier.domain.findings import Finding, Problem
from onepledge_ledger_verifier.domain.records import StoredEvent, wire_time
from onepledge_ledger_verifier.infrastructure.keys import Ed25519KeyRing

pytestmark = pytest.mark.unit

VECTORS = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "vectors"
SIGNATURES = json.loads((VECTORS / "signatures.json").read_text(encoding="utf-8"))
AT = datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)
ZEROS = "0" * 64


def contract_sha256(value: object) -> str:
    """SHA-256 of canonical JSON exactly as `registry.yaml` writes the rule."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chain(*payloads: dict[str, Any], event_type: str = "MEMBER_JOINED") -> list[StoredEvent]:
    """A valid stored chain of these payloads, one second apart."""
    events, prev = [], ZEROS
    for index, payload in enumerate(payloads):
        seq, recorded_at = index + 1, AT + timedelta(seconds=index)
        payload_hash = contract_sha256(payload)
        header = {
            "event_type": event_type,
            "payload_hash": payload_hash,
            "prev_hash": prev,
            "recorded_at": recorded_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "schema_version": 1,
            "seq": seq,
        }
        event_hash = contract_sha256(header)
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        events.append(StoredEvent(seq, event_type, text, payload_hash, prev, event_hash, recorded_at, 1))
        prev = event_hash
    return events


def three() -> list[StoredEvent]:
    return chain({"member_id": "a"}, {"member_id": "b"}, {"member_id": "c"})


def test_a_valid_chain_holds_and_its_event_hashes_recompute() -> None:
    events = three()
    assert first_chain_break(events) is None
    assert [event_hash_of(event) for event in events] == [event.event_hash for event in events]


def test_an_empty_ledger_is_broken_at_seq_1() -> None:
    assert first_chain_break([]) == Finding(1, Problem.SEQ_GAP)


def test_a_gap_in_seq_names_the_missing_seq() -> None:
    first, _, third = three()
    assert first_chain_break([first, third]) == Finding(2, Problem.SEQ_GAP)
    assert first_chain_break(three()[1:]) == Finding(1, Problem.SEQ_GAP)


def test_seq_1_with_a_non_zero_prev_hash_is_broken_at_seq_1() -> None:
    events = three()
    events[0] = replace(events[0], prev_hash="1" + ZEROS[1:])
    assert first_chain_break(events) == Finding(1, Problem.GENESIS_PREV_HASH)


def test_a_prev_hash_that_is_not_the_previous_event_hash_is_named() -> None:
    events = three()
    events[2] = replace(events[2], prev_hash=events[0].event_hash)
    assert first_chain_break(events) == Finding(3, Problem.PREV_HASH)


@pytest.mark.parametrize(
    "payload_text",
    ['{"member_id":"x"}', '{"member_id":"a","member_id":"a"}', '{"n":1.0}', '{"n":NaN}', "[1]", "not json"],
)
def test_a_payload_that_does_not_give_its_payload_hash_is_named(payload_text: str) -> None:
    events = three()
    events[1] = replace(events[1], payload_text=payload_text)
    assert first_chain_break(events) == Finding(2, Problem.PAYLOAD_HASH)


def test_a_payload_hash_changed_in_place_is_named_at_that_seq() -> None:
    events = three()
    events[1] = replace(events[1], payload_hash=ZEROS)
    assert first_chain_break(events) == Finding(2, Problem.PAYLOAD_HASH)


def test_the_same_payload_written_with_other_whitespace_still_holds() -> None:
    events = three()
    events[1] = replace(events[1], payload_text='{ "member_id" : "b" }')
    assert first_chain_break(events) is None


@pytest.mark.parametrize(
    "change",
    [
        {"event_hash": ZEROS},
        {"recorded_at": AT + timedelta(seconds=1, microseconds=5)},
        {"recorded_at": AT + timedelta(seconds=9)},
    ],
)
def test_a_header_changed_without_its_event_hash_is_named(change: dict[str, Any]) -> None:
    events = three()
    events[1] = replace(events[1], **change)
    assert first_chain_break(events) == Finding(2, Problem.EVENT_HASH)


def test_a_rewritten_history_with_every_hash_recomputed_still_breaks_the_next_link() -> None:
    events = three()
    forged = chain({"member_id": "a"}, {"member_id": "forged"}, {"member_id": "c"})
    assert first_chain_break([events[0], forged[1], events[2]]) == Finding(3, Problem.PREV_HASH)


def test_an_unknown_event_type_or_schema_version_is_named() -> None:
    (unknown,) = chain({"x": 1}, event_type="LOCK_STOLEN")
    assert first_chain_break([unknown]) == Finding(1, Problem.EVENT_TYPE)
    (version,) = chain({"x": 1})
    header = {
        "event_type": "MEMBER_JOINED",
        "payload_hash": version.payload_hash,
        "prev_hash": ZEROS,
        "recorded_at": wire_time(version.recorded_at),
        "schema_version": 2,
        "seq": 1,
    }
    second = replace(version, schema_version=2, event_hash=contract_sha256(header))
    assert first_chain_break([second]) == Finding(1, Problem.SCHEMA_VERSION)


def test_the_first_of_two_breaks_is_named() -> None:
    events = three()
    events[1] = replace(events[1], payload_hash=ZEROS)
    events[2] = replace(events[2], event_hash=ZEROS)
    assert first_chain_break(events) == Finding(2, Problem.PAYLOAD_HASH)


def test_strict_parsing_refuses_what_canonical_json_cannot_hash() -> None:
    assert parse_object('{"b":1,"a":"é"}') == {"b": 1, "a": "é"}
    assert canonical_json({"b": 1, "a": "é"}) == '{"a":"é","b":1}'.encode()
    for text in ('{"a":1e3}', '{"a":Infinity}', '"text"', "{"):
        with pytest.raises(NotCanonicalError):
            parse_object(text)
    assert body_hash_matches('{"a":1}', contract_sha256({"a": 1})) == {"a": 1}
    assert body_hash_matches('{"a":1}', ZEROS) is None
    assert body_hash_matches("{", contract_sha256({"a": 1})) is None


# The contract vectors (contracts/examples/vectors/signatures.json).


def test_the_vector_event_hashes_as_the_contract_says() -> None:
    vector = SIGNATURES["ledger_event"]
    recorded_at = datetime.fromisoformat(json.loads(vector["canonical_header_utf8"])["recorded_at"])
    event = StoredEvent(
        1,
        "MEMBER_JOINED",
        vector["canonical_payload_utf8"],
        vector["payload_hash"],
        ZEROS,
        vector["event_hash"],
        recorded_at,
        1,
    )
    assert first_chain_break([event]) is None
    assert event_hash_of(event) == vector["event_hash"]


def flip(signature: str, bit: int) -> str:
    raw = bytearray(base64.b64decode(signature))
    raw[bit // 8] ^= 1 << (bit % 8)
    return base64.b64encode(bytes(raw)).decode("ascii")


@pytest.mark.parametrize("name", ["certificate", "checkpoint"])
def test_the_vector_signatures_verify_and_one_flipped_bit_does_not(name: str) -> None:
    ring = Ed25519KeyRing({SIGNATURES["signing_key_id"]: SIGNATURES["public_key_b64"]})
    vector = SIGNATURES[name]
    message = canonical_json(parse_object(vector["canonical_body_utf8"]))
    assert message == vector["canonical_body_utf8"].encode("utf-8")
    assert ring.verifies(SIGNATURES["signing_key_id"], message, vector["signature"])
    for bit in (0, 255, 511):
        assert not ring.verifies(SIGNATURES["signing_key_id"], message, flip(vector["signature"], bit))
    assert not ring.verifies("another-key", message, vector["signature"])
    assert not ring.verifies(SIGNATURES["signing_key_id"], message, vector["signature"].rstrip("="))
    assert not ring.verifies(SIGNATURES["signing_key_id"], message, "AAAA")


def test_a_key_ring_refuses_a_key_that_is_not_32_bytes_of_base64() -> None:
    with pytest.raises(ValueError, match="32 bytes"):
        Ed25519KeyRing({"k": base64.b64encode(b"short").decode()})
    assert Ed25519KeyRing({"k": SIGNATURES["public_key_b64"]}).knows("k")
