"""Submission certificates (`registry.yaml` `CertificateBody`, `SignedCertificate`, SPEC 7).

The body is the double's (`certificates.py`): the submission's facts, a summary of counts, and
one item per request item in request order, where `HELD` is the certificate word for a CONFLICT
result. `body_hash` is the SHA-256 hex of the canonical body and the signature is Ed25519 over the
same bytes. `as_of_seq` is the seq of the `CERTIFICATE_ISSUED` event that records it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType

from onepledge_registry.domain.canonical_json import JsonValue, canonical_sha256
from onepledge_registry.domain.ledger import SCHEMA_VERSION, wire_time
from onepledge_registry.domain.submission import ItemResult
from onepledge_registry.domain.tokens import ItemOutcome, SubmissionKind

CERTIFICATE_STATUS: Mapping[ItemOutcome, str] = MappingProxyType(
    {
        ItemOutcome.LOCKED: "LOCKED",
        ItemOutcome.CONFLICT: "HELD",
        ItemOutcome.RELEASED: "RELEASED",
        ItemOutcome.REJECTED: "REJECTED",
    }
)

# Signs the canonical JSON of a body; the registry's Ed25519 signer.
type SignatureOf = Callable[[JsonValue], str]


@dataclass(frozen=True)
class CertificateFacts:
    """What one certificate states about one submission."""

    certificate_id: str
    member_id: str
    submission_id: str
    kind: SubmissionKind
    key_version: str
    as_of_seq: int
    issued_at: datetime


def certificate_body(facts: CertificateFacts, results: Sequence[ItemResult]) -> dict[str, JsonValue]:
    """The `CertificateBody`, in the double's key order."""
    statuses = [CERTIFICATE_STATUS[result.result] for result in results]
    return {
        "schema_version": SCHEMA_VERSION,
        "certificate_id": facts.certificate_id,
        "member_id": facts.member_id,
        "submission_id": facts.submission_id,
        "kind": facts.kind.value,
        "key_version": facts.key_version,
        "as_of_seq": facts.as_of_seq,
        "issued_at": wire_time(facts.issued_at),
        "summary": {
            "checked": len(statuses),
            "locked": statuses.count("LOCKED"),
            "held": statuses.count("HELD"),
            "released": statuses.count("RELEASED"),
            "rejected": statuses.count("REJECTED"),
        },
        "items": [
            {"asset_token": result.asset_token, "status": CERTIFICATE_STATUS[result.result]}
            for result in results
        ],
    }


@dataclass(frozen=True)
class SignedCertificate:
    """A certificate body, its hash and its signature."""

    certificate_id: str
    member_id: str
    submission_id: str
    as_of_seq: int
    body: Mapping[str, JsonValue]
    body_hash: str
    signature: str
    signing_key_id: str

    @classmethod
    def sign(
        cls, facts: CertificateFacts, results: Sequence[ItemResult], signature_of: SignatureOf, key_id: str
    ) -> SignedCertificate:
        """The certificate of a submission, signed."""
        body = certificate_body(facts, results)
        return cls(
            facts.certificate_id,
            facts.member_id,
            facts.submission_id,
            facts.as_of_seq,
            body,
            canonical_sha256(body),
            signature_of(body),
            key_id,
        )

    def to_json(self) -> dict[str, JsonValue]:
        """The `SignedCertificate` wire shape."""
        return {
            "body": dict(self.body),
            "body_hash": self.body_hash,
            "signature": self.signature,
            "signing_key_id": self.signing_key_id,
        }

    def issued_payload(self) -> dict[str, JsonValue]:
        """The payload of its `CERTIFICATE_ISSUED` event (the double's)."""
        return {
            "certificate_id": self.certificate_id,
            "member_id": self.member_id,
            "submission_id": self.submission_id,
            "body_hash": self.body_hash,
        }
