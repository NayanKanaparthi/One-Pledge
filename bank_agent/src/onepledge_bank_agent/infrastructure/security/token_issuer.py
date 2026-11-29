"""`JwtTokenIssuer`: the `TokenIssuer` port on PyJWT (SPEC 16.2).

Tokens are HS256 JWTs signed with this bank's `JWT_SECRET`, issued by `onepledge-bank-agent` for
the audience of this bank's code. Decoding accepts exactly the algorithm list `["HS256"]` (so a
token whose header says `none` or another algorithm is refused), requires `iss`, `aud`, `exp`,
`iat`, `sub`, `nbf`, `role`, `tv` and `jti`, and checks every claim's form. The times are checked by
the caller against the injected clock with 5 seconds of leeway (`TokenClaims.require_current`), so
they are not checked here twice against another clock.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import jwt

from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import UnauthenticatedError
from onepledge_bank_agent.domain.tokens import ISSUER, TokenClaims

ALGORITHM = "HS256"
REQUIRED = ("iss", "aud", "exp", "iat", "nbf", "sub", "role", "tv", "jti")


def _epoch(moment: datetime) -> int:
    """Whole seconds since the epoch (a JWT NumericDate)."""
    return int(moment.timestamp())


def _uuid(text: object) -> uuid.UUID:
    """A claim that must be a canonical lower case UUID (SPEC_DECISIONS 75)."""
    if not isinstance(text, str):
        raise UnauthenticatedError
    try:
        value = uuid.UUID(text)
    except ValueError:
        raise UnauthenticatedError from None
    if str(value) != text:
        raise UnauthenticatedError
    return value


def _time(value: object) -> datetime:
    """A NumericDate claim: an integer number of seconds, never a boolean or a fraction."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise UnauthenticatedError
    try:
        return datetime.fromtimestamp(value, UTC)
    except (OverflowError, OSError, ValueError):
        raise UnauthenticatedError from None


class JwtTokenIssuer:
    """Signs and decodes one bank's access tokens."""

    def __init__(self, secret: str, bank_code: str, lifetime_seconds: int) -> None:
        self._key = secret.encode("utf-8")
        self._audience = bank_code
        self._lifetime = lifetime_seconds

    @property
    def lifetime_seconds(self) -> int:
        """`ACCESS_TOKEN_TTL_SECONDS`."""
        return self._lifetime

    def issue(self, claims: TokenClaims) -> str:
        """The signed token."""
        payload = {
            "iss": ISSUER,
            "aud": self._audience,
            "sub": str(claims.user_id),
            "role": claims.role.value,
            "tv": claims.token_version,
            "iat": _epoch(claims.issued_at),
            "nbf": _epoch(claims.issued_at),
            "exp": _epoch(claims.expires_at),
            "jti": str(claims.token_id),
        }
        return jwt.encode(payload, self._key, algorithm=ALGORITHM)

    def decode(self, token: str) -> TokenClaims:
        """The claims of a valid token of this bank; `UnauthenticatedError` for anything else."""
        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                self._key,
                algorithms=[ALGORITHM],
                audience=self._audience,
                issuer=ISSUER,
                options={
                    "require": list(REQUIRED),
                    "verify_exp": False,
                    "verify_iat": False,
                    "verify_nbf": False,
                },
            )
        except jwt.PyJWTError:
            raise UnauthenticatedError from None
        role, version = payload["role"], payload["tv"]
        if role not in Role.__members__ or not isinstance(version, int) or isinstance(version, bool):
            raise UnauthenticatedError
        if payload["nbf"] != payload["iat"] or version < 0:
            raise UnauthenticatedError
        return TokenClaims(
            _uuid(payload["sub"]),
            Role(role),
            version,
            _time(payload["iat"]),
            _time(payload["exp"]),
            _uuid(payload["jti"]),
        )
