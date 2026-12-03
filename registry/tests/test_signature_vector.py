"""`contracts/examples/vectors/signatures.json` recomputed by the registry's own code (WP6, decision 21).

The certificate body is built by `SignedCertificate.sign` from the example's facts, the checkpoint
body by `CheckpointBody`, both serialised by the domain's canonical JSON and signed by `Ed25519Signer` with
the published test seed. Ed25519 is deterministic, so the signatures must equal the vector's. The
running registry refuses this seed (decision 21); only this test uses it, through the signer
directly. The verification here uses `cryptography` and the canonical JSON rule of `registry.yaml`
written out again, not the code under test.
"""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from onepledge_registry.domain.canonical_json import canonical_json, canonical_sha256
from onepledge_registry.domain.certificate import CertificateFacts, SignedCertificate
from onepledge_registry.domain.checkpoint import CheckpointBody, SignedCheckpoint
from onepledge_registry.domain.submission import ItemResult
from onepledge_registry.domain.tokens import ItemOutcome, SubmissionKind
from onepledge_registry.infrastructure.signing import Ed25519Signer

pytestmark = [pytest.mark.unit, pytest.mark.contract]

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples"
VECTOR = json.loads((EXAMPLES / "vectors" / "signatures.json").read_text(encoding="utf-8"))
CERTIFICATE_EXAMPLE = json.loads((EXAMPLES / "registry" / "certificate.response.json").read_text("utf-8"))
CHECKPOINT_EXAMPLE = json.loads(
    (EXAMPLES / "registry" / "checkpoint_latest.response.json").read_text("utf-8")
)


def contract_canonical(value: object) -> bytes:
    """The canonical JSON rule exactly as `registry.yaml` writes it."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def verifies(public_key_b64: str, body: object, signature_b64: str) -> bool:
    key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
    try:
        key.verify(base64.b64decode(signature_b64), contract_canonical(body))
    except InvalidSignature:
        return False
    return True


def flip_one_bit(signature_b64: str, bit: int) -> str:
    raw = bytearray(base64.b64decode(signature_b64))
    raw[bit // 8] ^= 1 << (bit % 8)
    return base64.b64encode(bytes(raw)).decode("ascii")


@pytest.fixture
def signer() -> Ed25519Signer:
    return Ed25519Signer(base64.b64decode(VECTOR["signing_seed_b64"]), VECTOR["signing_key_id"])


def example_certificate(signer: Ed25519Signer) -> SignedCertificate:
    body: dict[str, Any] = CERTIFICATE_EXAMPLE["body"]
    facts = CertificateFacts(
        certificate_id=body["certificate_id"],
        member_id=body["member_id"],
        submission_id=body["submission_id"],
        kind=SubmissionKind(body["kind"]),
        key_version=body["key_version"],
        as_of_seq=body["as_of_seq"],
        issued_at=datetime(2026, 10, 22, 14, 3, 11, tzinfo=UTC),
    )
    outcome = {"HELD": ItemOutcome.CONFLICT, "LOCKED": ItemOutcome.LOCKED}
    results = [
        ItemResult(item_ref=f"item-{index}", asset_token=item["asset_token"], result=outcome[item["status"]])
        for index, item in enumerate(body["items"])
    ]
    return SignedCertificate.sign(facts, results, signer.sign, signer.key_id)


def test_the_signer_of_the_published_seed_has_the_published_public_key(signer: Ed25519Signer) -> None:
    assert signer.public_key_b64() == VECTOR["public_key_b64"]


def test_the_certificate_body_hash_and_signature_are_the_vectors(signer: Ed25519Signer) -> None:
    certificate = example_certificate(signer)
    vector = VECTOR["certificate"]
    assert canonical_json(certificate.body) == vector["canonical_body_utf8"].encode("utf-8")
    assert contract_canonical(certificate.body) == vector["canonical_body_utf8"].encode("utf-8")
    assert certificate.body_hash == vector["body_hash"]
    assert certificate.body_hash == hashlib.sha256(contract_canonical(certificate.body)).hexdigest()
    assert certificate.signature == vector["signature"]
    assert certificate.to_json() == CERTIFICATE_EXAMPLE


def test_the_checkpoint_signature_is_the_vectors(signer: Ed25519Signer) -> None:
    example = CHECKPOINT_EXAMPLE["body"]
    body = CheckpointBody(
        example["checkpoint_seq"],
        example["last_event_seq"],
        example["head_hash"],
        datetime(2026, 10, 22, 14, 3, 12, tzinfo=UTC),
    )
    vector = VECTOR["checkpoint"]
    assert canonical_json(body.to_json()) == vector["canonical_body_utf8"].encode("utf-8")
    signed = SignedCheckpoint(body, signer.sign(body.to_json()), signer.key_id)
    assert signed.signature == vector["signature"]
    assert signed.to_json() == CHECKPOINT_EXAMPLE


def test_the_vector_signatures_verify_with_the_published_key() -> None:
    key = VECTOR["public_key_b64"]
    certificate_body_bytes = json.loads(VECTOR["certificate"]["canonical_body_utf8"])
    checkpoint_body_bytes = json.loads(VECTOR["checkpoint"]["canonical_body_utf8"])
    assert verifies(key, certificate_body_bytes, VECTOR["certificate"]["signature"])
    assert verifies(key, checkpoint_body_bytes, VECTOR["checkpoint"]["signature"])


@pytest.mark.parametrize("bit", [0, 7, 255, 511])
def test_one_flipped_signature_bit_fails_verification(signer: Ed25519Signer, bit: int) -> None:
    certificate = example_certificate(signer)
    key = signer.public_key_b64()
    assert verifies(key, certificate.body, certificate.signature)
    assert not verifies(key, certificate.body, flip_one_bit(certificate.signature, bit))


def test_a_certificate_body_changed_after_signing_fails_verification_and_its_hash(
    signer: Ed25519Signer,
) -> None:
    certificate = example_certificate(signer)
    changed = json.loads(json.dumps(certificate.body))
    changed["summary"]["locked"] += 1
    assert not verifies(signer.public_key_b64(), changed, certificate.signature)
    assert canonical_sha256(changed) != certificate.body_hash


def test_the_flip_helper_changes_exactly_one_bit() -> None:
    signature = VECTOR["certificate"]["signature"]
    before, after = base64.b64decode(signature), base64.b64decode(flip_one_bit(signature, 9))
    differing = sum(bin(a ^ b).count("1") for a, b in zip(before, after, strict=True))
    assert differing == 1
