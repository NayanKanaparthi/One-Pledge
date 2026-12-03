"""IssueCertificate: the signed certificate of one submission and its `CERTIFICATE_ISSUED` event (SPEC 6, 7).

It runs after the item events, inside the submission's unit of work (BUILD_INSTRUCTIONS C5). The
certificate's `as_of_seq` is the seq of its `CERTIFICATE_ISSUED` event, which is the
`SubmissionResult.as_of_seq`.
"""

from __future__ import annotations

from collections.abc import Sequence

from onepledge_registry.application.ports import CheckpointSigner
from onepledge_registry.application.recording import Step
from onepledge_registry.domain.certificate import CertificateFacts, SignedCertificate
from onepledge_registry.domain.ledger import EventType
from onepledge_registry.domain.submission import ItemResult, Submission


class IssueCertificate:
    """Signs certificates with the registry's key."""

    def __init__(self, signer: CheckpointSigner) -> None:
        self._signer = signer

    def within(
        self, step: Step, certificate_id: str, submission: Submission, results: Sequence[ItemResult]
    ) -> SignedCertificate:
        """Sign, store and record the certificate of the step's submission."""
        facts = CertificateFacts(
            certificate_id=certificate_id,
            member_id=step.member_id,
            submission_id=step.submission_id,
            kind=submission.kind,
            key_version=submission.key_version,
            as_of_seq=step.next_seq,
            issued_at=step.now,
        )
        certificate = SignedCertificate.sign(facts, results, self._signer.sign, self._signer.key_id)
        step.transaction.add_certificate(certificate)
        step.record(EventType.CERTIFICATE_ISSUED, certificate.issued_payload())
        return certificate
