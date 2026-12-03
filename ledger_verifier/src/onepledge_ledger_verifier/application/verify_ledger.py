"""VerifyLedger: `onepledge-ledger-verifier verify` (SPEC 8, the PDF's verifier row).

It reads one snapshot of the registry's rows and recomputes, itself, everything they claim:

1. The hash chain from seq 1 (`first_chain_break`): its first broken seq.
2. Each checkpoint, by `checkpoint_seq`: its key id is configured, its signature over the canonical
   `CheckpointBody` verifies, and its `head_hash` is the `event_hash` of the event `last_event_seq`
   names. A checkpoint signed over an older head than the seq it names fails the last check.
3. Each certificate, by `as_of_seq`: its `body_hash` is the SHA-256 of the canonical stored body, its
   key id is configured, and its signature over that body verifies.

The answer is the finding with the lowest seq (a chain problem before a checkpoint before a
certificate at the same seq), or a verdict that everything holds. Keys come only from the
configuration, never from the database, so a registry that rewrote its own rows cannot make them
verify without the signing seed.
"""

from __future__ import annotations

from collections.abc import Mapping

from onepledge_ledger_verifier.application.ports import LedgerSource, SignatureChecker
from onepledge_ledger_verifier.domain.canonical_json import NotCanonicalError, canonical_json, parse_object
from onepledge_ledger_verifier.domain.chain import body_hash_matches, first_chain_break
from onepledge_ledger_verifier.domain.findings import Finding, Problem, Verdict
from onepledge_ledger_verifier.domain.records import StoredCertificate, StoredCheckpoint, StoredEvent


def _checkpoint_events(events: tuple[StoredEvent, ...]) -> dict[int, int]:
    """The seq of the `CHECKPOINT_SIGNED` event of each `checkpoint_seq` its payload names."""
    found: dict[int, int] = {}
    for event in events:
        if event.event_type != "CHECKPOINT_SIGNED":
            continue
        try:
            named = parse_object(event.payload_text).get("checkpoint_seq")
        except NotCanonicalError:
            continue
        if isinstance(named, int) and not isinstance(named, bool):
            found.setdefault(named, event.seq)
    return found


class VerifyLedger:
    """Recomputes the chain, the checkpoints and the certificates of one snapshot."""

    def __init__(self, source: LedgerSource, keys: SignatureChecker) -> None:
        self._source = source
        self._keys = keys

    def run(self) -> Verdict:
        """The verdict of the snapshot read now."""
        snapshot = self._source.read()
        findings: list[Finding] = []
        chain = first_chain_break(snapshot.events)
        if chain is not None:
            findings.append(chain)
        hashes = {event.seq: event.event_hash for event in snapshot.events}
        signed = _checkpoint_events(snapshot.events)
        for checkpoint in snapshot.checkpoints:
            finding = self._checkpoint(checkpoint, hashes, signed)
            if finding is not None:
                findings.append(finding)
        for certificate in snapshot.certificates:
            finding = self._certificate(certificate)
            if finding is not None:
                findings.append(finding)
        first = min(findings, key=lambda found: found.seq) if findings else None
        head_seq = snapshot.events[-1].seq if snapshot.events else 0
        return Verdict(head_seq, len(snapshot.checkpoints), len(snapshot.certificates), first)

    def _checkpoint(
        self, checkpoint: StoredCheckpoint, hashes: Mapping[int, str], signed: Mapping[int, int]
    ) -> Finding | None:
        seq = signed.get(checkpoint.checkpoint_seq, checkpoint.last_event_seq)
        subject = f"checkpoint {checkpoint.checkpoint_seq} over seq {checkpoint.last_event_seq}"
        if not self._keys.knows(checkpoint.signing_key_id):
            return Finding(seq, Problem.CHECKPOINT_KEY, subject)
        message = canonical_json(checkpoint.body())
        if not self._keys.verifies(checkpoint.signing_key_id, message, checkpoint.signature):
            return Finding(seq, Problem.CHECKPOINT_SIGNATURE, subject)
        if hashes.get(checkpoint.last_event_seq) != checkpoint.head_hash:
            return Finding(seq, Problem.CHECKPOINT_HEAD, subject)
        return None

    def _certificate(self, certificate: StoredCertificate) -> Finding | None:
        subject = f"certificate {certificate.certificate_id}"
        body = body_hash_matches(certificate.body_text, certificate.body_hash)
        if body is None:
            return Finding(certificate.as_of_seq, Problem.CERTIFICATE_BODY_HASH, subject)
        if not self._keys.knows(certificate.signing_key_id):
            return Finding(certificate.as_of_seq, Problem.CERTIFICATE_KEY, subject)
        if not self._keys.verifies(certificate.signing_key_id, canonical_json(body), certificate.signature):
            return Finding(certificate.as_of_seq, Problem.CERTIFICATE_SIGNATURE, subject)
        return None
