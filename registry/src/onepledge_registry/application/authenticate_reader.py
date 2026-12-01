"""AuthenticateReader: `X-API-Key` on the ledger reads, a member's key or the auditor's (`registry.yaml`).

`GET /v1/ledger/events` and `GET /v1/checkpoints/latest` accept every member key and the auditor
key, as the double's `reader_role` does; every other route takes a member key only
(SPEC_DECISIONS 27). A missing, unknown or switched off key is UnauthenticatedError.
"""

from __future__ import annotations

from onepledge_registry.application.authenticate_member import active_credential
from onepledge_registry.application.ports import CredentialDirectory
from onepledge_registry.domain.errors import UnauthenticatedError
from onepledge_registry.domain.members import ActiveCredential


class AuthenticateReader:
    """Finds the active credential, a member's or the auditor's, of a ledger read."""

    def __init__(self, credentials: CredentialDirectory) -> None:
        self._credentials = credentials

    def run(self, api_key: str | None) -> ActiveCredential:
        """The active credential, or UnauthenticatedError."""
        credential = active_credential(self._credentials, api_key)
        if credential is None:
            raise UnauthenticatedError
        return credential
