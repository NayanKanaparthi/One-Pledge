"""AuthenticateMember: `X-API-Key` to a member id, by the SHA-256 of the key (SPEC 5.2, `registry.yaml`).

The key itself is never stored or logged; only its SHA-256 is looked up in `api_credentials`.
"""

from __future__ import annotations

import hashlib

from onepledge_registry.application.ports import CredentialDirectory
from onepledge_registry.domain.errors import UnauthenticatedError


class AuthenticateMember:
    """Finds the member of an active credential."""

    def __init__(self, credentials: CredentialDirectory) -> None:
        self._credentials = credentials

    def run(self, api_key: str | None) -> str:
        """The member id, or UnauthenticatedError for a missing, unknown or switched off key."""
        if not api_key:
            raise UnauthenticatedError
        member_id = self._credentials.member_for(hashlib.sha256(api_key.encode("utf-8")).hexdigest())
        if member_id is None:
            raise UnauthenticatedError
        return member_id
