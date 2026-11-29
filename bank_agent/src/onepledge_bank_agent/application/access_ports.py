"""The ports of sign-in and user administration (SPEC 8.6, 16.1, 16.2): users, login attempts,
password hashing and access tokens. Infrastructure implements them; the unit of work exposes the
two repositories.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from onepledge_bank_agent.application.read_models import Page, Window
from onepledge_bank_agent.domain.login_policy import LoginAttempt
from onepledge_bank_agent.domain.tokens import TokenClaims
from onepledge_bank_agent.domain.users import User


class UserRepository(Protocol):
    """`users`. A user is never deleted; it is deactivated (SPEC_DECISIONS 106)."""

    def get(self, user_id: uuid.UUID, *, for_update: bool = False) -> User | None:
        """One user, optionally locked for the rest of the transaction."""
        ...

    def by_email(self, email: str) -> User | None:
        """The user with this email (stored form)."""
        ...

    def add(self, user: User) -> None:
        """Insert a new user; refused with `StoreRefusedError` (UNIQUE) when the email is taken."""
        ...

    def save(self, user: User) -> None:
        """Store a user's display name, role, active flag, token version, password hash and update time."""
        ...

    def page(self, window: Window) -> Page[User]:
        """A page of users ordered by email."""
        ...

    def active_admins(self, *, for_update: bool = False) -> list[uuid.UUID]:
        """The ids of the active administrators, ordered; with `for_update` their rows are locked, so two
        administrators cannot demote each other at the same moment (SPEC 18.2)."""
        ...


class LoginAttemptRepository(Protocol):
    """`login_attempts`: one row per sign-in attempt, insert-only."""

    def hold(self, email_sha256: str, client_addr: str) -> None:
        """Hold the locks of this email hash and this address until the unit of work ends, so the
        attempts of either are counted and recorded one at a time (SPEC 16.2)."""
        ...

    def add(self, attempt: LoginAttempt) -> None:
        """Record one attempt."""
        ...

    def failures_for_email(self, email_sha256: str, since: datetime) -> list[datetime]:
        """The times of FAILED attempts for this email hash after `since`, oldest first."""
        ...

    def failures_from_address(self, client_addr: str, since: datetime) -> list[datetime]:
        """The times of FAILED attempts from this client address after `since`, oldest first."""
        ...

    def last_success(self, email_sha256: str) -> datetime | None:
        """The time of the last SUCCEEDED attempt for this email hash."""
        ...


class AccessStores(Protocol):
    """Who may sign in: the bank's users and every sign-in attempt."""

    @property
    def users(self) -> UserRepository:
        """`users`."""
        ...

    @property
    def login_attempts(self) -> LoginAttemptRepository:
        """`login_attempts`."""
        ...


class PasswordHasher(Protocol):
    """Argon2id hashing of passwords (SPEC 16.1). A password is never logged, audited or returned."""

    def hash(self, password: str) -> str:
        """The encoded hash of a password."""
        ...

    def verify(self, password_hash: str, password: str) -> bool:
        """True when the password matches the hash; False for any mismatch or unusable hash."""
        ...

    def verify_against_dummy(self, password: str) -> None:
        """One verification against a fixed dummy hash, so an unknown email takes as long as a known one."""
        ...

    def needs_rehash(self, password_hash: str) -> bool:
        """True when the hash was made with other parameters than the current ones."""
        ...


class TokenIssuer(Protocol):
    """Signs and decodes access tokens (SPEC 16.2): HS256 with this bank's secret and audience."""

    @property
    def lifetime_seconds(self) -> int:
        """`ACCESS_TOKEN_TTL_SECONDS`: what a token's `exp` is after its `iat`."""
        ...

    def issue(self, claims: TokenClaims) -> str:
        """The signed token of these claims."""
        ...

    def decode(self, token: str) -> TokenClaims:
        """The claims of a token signed by this bank for this bank; `UnauthenticatedError` for anything
        else (signature, algorithm, issuer, audience, a missing or malformed claim). Times are checked
        by the caller against its clock (`TokenClaims.require_current`)."""
        ...
