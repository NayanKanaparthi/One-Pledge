"""VerifyLedger over an in-memory snapshot: the checkpoint and certificate checks, and which seq is named.

The snapshot is a small registry ledger built here: seq 1 and 2 `MEMBER_JOINED`, checkpoint 1 over
seq 2 and its `CHECKPOINT_SIGNED` at seq 3, a `CERTIFICATE_ISSUED` at seq 4 with its signed
certificate, then checkpoint 2 over seq 4 and its `CHECKPOINT_SIGNED` at seq 5. Signatures are made
with a fresh Ed25519 key, and the verifier gets its public key, as an auditor's
`REGISTRY_PUBLIC_KEYS` would give it.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from onepledge_ledger_verifier.application.verify_ledger import VerifyLedger
from onepledge_ledger_verifier.domain.canonical_json import JsonValue, canonical_json, canonical_sha256
from onepledge_ledger_verifier.domain.chain import event_hash_of
from onepledge_ledger_verifier.domain.findings import Finding, Problem
from onepledge_ledger_verifier.domain.records import (
    LedgerSnapshot,
    StoredCertificate,
    StoredCheckpoint,
    StoredEvent,
)
from onepledge_ledger_verifier.infrastructure.keys import Ed25519KeyRing

pytestmark = pytest.mark.unit

AT = datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)
KEY_ID = "registry-test-1"
CERTIFICATE_ID = "6d0b8f8e-3b7e-4c43-9a51-0f4b7f0e9a11"


@dataclass(frozen=True)
class Source:
    snapshot: LedgerSnapshot

    def read(self) -> LedgerSnapshot:
        return self.snapshot


class Builder:
    """Appends events with correct hashes and signs checkpoints and certificates with one key."""

    def __init__(self) -> None:
        self.key = Ed25519PrivateKey.generate()
        self.events: list[StoredEvent] = []

    def ring(self) -> Ed25519KeyRing:
        raw = self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        return Ed25519KeyRing({KEY_ID: base64.b64encode(raw).decode("ascii")})

    def sign(self, body: JsonValue) -> str:
        return base64.b64encode(self.key.sign(canonical_json(body))).decode("ascii")

    def append(self, event_type: str, payload: dict[str, JsonValue]) -> StoredEvent:
        prev = self.events[-1].event_hash if self.events else "0" * 64
        seq = len(self.events) + 1
        draft = StoredEvent(seq, event_type, json.dumps(payload), canonical_sha256(payload), prev, "", AT, 1)
        event = replace(draft, event_hash=event_hash_of(draft))
        self.events.append(event)
        return event

    def checkpoint(self, checkpoint_seq: int) -> StoredCheckpoint:
        head = self.events[-1]
        draft = StoredCheckpoint(checkpoint_seq, head.seq, head.event_hash, AT, "", KEY_ID)
        signed = replace(draft, signature=self.sign(draft.body()))
        self.append(
            "CHECKPOINT_SIGNED",
            {"checkpoint_seq": checkpoint_seq, "last_event_seq": head.seq, "head_hash": head.event_hash},
        )
        return signed

    def certificate(self) -> StoredCertificate:
        body: dict[str, JsonValue] = {"certificate_id": CERTIFICATE_ID, "summary": {"locked": 1, "held": 0}}
        event = self.append("CERTIFICATE_ISSUED", {"certificate_id": CERTIFICATE_ID, "body_hash": "h"})
        return StoredCertificate(
            CERTIFICATE_ID, event.seq, json.dumps(body), canonical_sha256(body), self.sign(body), KEY_ID
        )


@pytest.fixture
def ledger() -> tuple[Builder, LedgerSnapshot]:
    builder = Builder()
    builder.append("MEMBER_JOINED", {"member_id": "a"})
    builder.append("MEMBER_JOINED", {"member_id": "b"})
    first = builder.checkpoint(1)
    certificate = builder.certificate()
    second = builder.checkpoint(2)
    return builder, LedgerSnapshot(tuple(builder.events), (first, second), (certificate,))


def verify(builder: Builder, snapshot: LedgerSnapshot) -> Finding | None:
    return VerifyLedger(Source(snapshot), builder.ring()).run().first


def flip_one_bit(signature: str) -> str:
    raw = bytearray(base64.b64decode(signature))
    raw[0] ^= 1
    return base64.b64encode(bytes(raw)).decode("ascii")


def test_a_clean_ledger_verifies_with_its_counts(ledger: tuple[Builder, LedgerSnapshot]) -> None:
    builder, snapshot = ledger
    verdict = VerifyLedger(Source(snapshot), builder.ring()).run()
    assert (verdict.holds, verdict.head_seq, verdict.checkpoints, verdict.certificates) == (True, 5, 2, 1)
    assert verdict.sentence == (
        "The ledger verifies: the hash chain holds from seq 1 to 5, 2 checkpoints and 1 certificates "
        "verify under REGISTRY_PUBLIC_KEYS."
    )


def test_a_flipped_checkpoint_signature_bit_names_its_checkpoint_signed_event(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    first, second = snapshot.checkpoints
    broken = replace(snapshot, checkpoints=(first, replace(second, signature=flip_one_bit(second.signature))))
    finding = verify(builder, broken)
    assert finding == Finding(5, Problem.CHECKPOINT_SIGNATURE, "checkpoint 2 over seq 4")
    assert finding.sentence == (
        "The ledger does not verify. First broken seq 5: checkpoint 2 over seq 4: its signature does not "
        "verify under REGISTRY_PUBLIC_KEYS."
    )


def test_a_checkpoint_signed_over_an_older_head_than_the_seq_it_names_is_broken(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    first, second = snapshot.checkpoints
    older = replace(second, head_hash=snapshot.events[2].event_hash)
    resigned = replace(older, signature=builder.sign(older.body()))
    finding = verify(builder, replace(snapshot, checkpoints=(first, resigned)))
    assert finding == Finding(5, Problem.CHECKPOINT_HEAD, "checkpoint 2 over seq 4")


def test_a_checkpoint_under_an_unknown_key_or_beyond_the_head_is_broken(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    first, second = snapshot.checkpoints
    unknown = replace(second, signing_key_id="registry-other")
    assert verify(builder, replace(snapshot, checkpoints=(first, unknown))) == Finding(
        5, Problem.CHECKPOINT_KEY, "checkpoint 2 over seq 4"
    )
    beyond = replace(second, checkpoint_seq=3, last_event_seq=9)
    resigned = replace(beyond, signature=builder.sign(beyond.body()))
    assert verify(builder, replace(snapshot, checkpoints=(first, resigned))) == Finding(
        9, Problem.CHECKPOINT_HEAD, "checkpoint 3 over seq 9"
    )


def test_a_certificate_body_changed_without_re_signing_names_the_certificate(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    (certificate,) = snapshot.certificates
    body = json.loads(certificate.body_text)
    body["summary"]["locked"] += 1
    changed = replace(certificate, body_text=json.dumps(body))
    finding = verify(builder, replace(snapshot, certificates=(changed,)))
    assert finding == Finding(4, Problem.CERTIFICATE_BODY_HASH, f"certificate {CERTIFICATE_ID}")
    assert CERTIFICATE_ID in finding.sentence and "seq 4" in finding.sentence


def test_a_certificate_whose_hash_and_body_agree_but_signature_does_not_is_broken(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    (certificate,) = snapshot.certificates
    body = json.loads(certificate.body_text)
    body["summary"]["locked"] += 1
    rehashed = replace(certificate, body_text=json.dumps(body), body_hash=canonical_sha256(body))
    assert verify(builder, replace(snapshot, certificates=(rehashed,))) == Finding(
        4, Problem.CERTIFICATE_SIGNATURE, f"certificate {CERTIFICATE_ID}"
    )
    unknown = replace(certificate, signing_key_id="registry-other")
    assert verify(builder, replace(snapshot, certificates=(unknown,))) == Finding(
        4, Problem.CERTIFICATE_KEY, f"certificate {CERTIFICATE_ID}"
    )


def test_the_lowest_seq_is_named_when_several_objects_are_broken(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    first, second = snapshot.checkpoints
    (certificate,) = snapshot.certificates
    events = list(snapshot.events)
    events[4] = replace(events[4], event_hash="0" * 64)
    broken = LedgerSnapshot(
        tuple(events),
        (first, replace(second, signature=flip_one_bit(second.signature))),
        (replace(certificate, body_hash="0" * 64),),
    )
    expected = Finding(4, Problem.CERTIFICATE_BODY_HASH, f"certificate {CERTIFICATE_ID}")
    assert verify(builder, broken) == expected
    events[1] = replace(events[1], payload_hash="0" * 64)
    assert verify(builder, replace(broken, events=tuple(events))) == Finding(2, Problem.PAYLOAD_HASH)


def test_a_checkpoint_with_no_checkpoint_signed_event_is_named_by_the_seq_it_covers(
    ledger: tuple[Builder, LedgerSnapshot],
) -> None:
    builder, snapshot = ledger
    first, second = snapshot.checkpoints
    events = snapshot.events[:4]
    finding = verify(builder, replace(snapshot, events=events, checkpoints=(first, flipped(second))))
    assert finding == Finding(4, Problem.CHECKPOINT_SIGNATURE, "checkpoint 2 over seq 4")


def flipped(checkpoint: StoredCheckpoint) -> StoredCheckpoint:
    return replace(checkpoint, signature=flip_one_bit(checkpoint.signature))


def test_an_empty_snapshot_is_broken_at_seq_1() -> None:
    builder = Builder()
    verdict = VerifyLedger(Source(LedgerSnapshot((), (), ())), builder.ring()).run()
    assert (verdict.holds, verdict.head_seq, verdict.first) == (False, 0, Finding(1, Problem.SEQ_GAP))
