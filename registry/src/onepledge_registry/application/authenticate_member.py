"""AuthenticateMember: `X-API-Key` to a member, by the SHA-256 of the key (SPEC 5.2, `registry.yaml`).

The key itself is never stored or logged; only its SHA-256 is looked up in `api_credentials`. The
auditor's key is no member's key: on a member route it is refused like an unknown key, as the
double's `authenticate` refuses it (SPEC_DECISIONS 27).
"""

from __future__ import annotations

import hashlib

from onepledge_registry.application.ports import CredentialDirectory
from onepledge_registry.domain.errors import UnauthenticatedError
from onepledge_registry.domain.members import ActiveCredential, MemberCaller


def active_credential(credentials: CredentialDirectory, api_key: str | None) -> ActiveCredential | None:
    """The active credential of a presented key, or None for a missing or unknown one."""
    if not api_key:
        return None
    return credentials.credential_for(hashlib.sha256(api_key.encode("utf-8")).hexdigest())


class AuthenticateMember:
    """Finds the member of an active member credential."""

    def __init__(self, credentials: CredentialDirectory) -> None:
        self._credentials = credentials

    def run(self, api_key: str | None) -> MemberCaller:
        """The credential and its member; UnauthenticatedError for a key that is not an active member's."""
        credential = active_credential(self._credentials, api_key)
        if credential is None or credential.member_id is None:
            raise UnauthenticatedError
        return MemberCaller(credential.credential_id, credential.member_id)
