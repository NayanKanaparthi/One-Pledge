"""FetchCertificate: one of the caller's signed certificates (`GET /v1/certificates/{certificate_id}`).

The certificate is returned exactly as it was signed inside its submission (SPEC 7). A certificate
of another member is answered like one that does not exist, so its existence is not revealed (the
double's `CertificateIssuer.for_member`).
"""

from __future__ import annotations

from onepledge_registry.application.ports import SignedRecords
from onepledge_registry.domain.certificate import SignedCertificate
from onepledge_registry.domain.errors import CertificateNotFoundError


class FetchCertificate:
    """Reads a certificate for its own member."""

    def __init__(self, records: SignedRecords) -> None:
        self._records = records

    def run(self, member_id: str, certificate_id: str) -> SignedCertificate:
        """The certificate, or CertificateNotFoundError when it is unknown or another member's."""
        certificate = self._records.certificate(certificate_id)
        if certificate is None or certificate.member_id != member_id:
            raise CertificateNotFoundError
        return certificate
