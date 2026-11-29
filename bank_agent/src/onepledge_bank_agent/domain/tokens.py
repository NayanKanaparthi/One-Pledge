"""Access tokens: what one carries and when it is valid (SPEC 16.2).

A token names its user, role and the user's `token_version`, its issue and expiry times and its
own id. The signature, algorithm, issuer and audience are checked where the token is decoded;
the times are checked here against the injected clock, with 5 seconds of leeway, so a test can
prove an expired token is refused without waiting for it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import UnauthenticatedError

ISSUER = "onepledge-bank-agent"
"""The `iss` of every token of a bank agent."""
BEARER = "Bearer"
"""The `token_type` of a login answer and the scheme of the `Authorization` header."""
LEEWAY = timedelta(seconds=5)


@dataclass(frozen=True)
class TokenClaims:
    """The claims of one access token (`sub`, `role`, `tv`, `iat` and `nbf`, `exp`, `jti`)."""

    user_id: uuid.UUID
    role: Role
    token_version: int
    issued_at: datetime
    expires_at: datetime
    token_id: uuid.UUID

    def require_current(self, now: datetime) -> None:
        """`UnauthenticatedError` unless now lies between issue (`iat` and `nbf`) and expiry, give or take
        the leeway."""
        if now + LEEWAY < self.issued_at or now - LEEWAY >= self.expires_at:
            raise UnauthenticatedError
