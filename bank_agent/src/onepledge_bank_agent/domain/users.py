"""Users of one bank's agent, their emails and passwords, and the rules on changing them (SPEC 16.1,
16.2, 18.2).

An email is compared and stored in one form: trimmed of ASCII white space and lower cased by the
ASCII rule (SPEC_DECISIONS 133.3). A password is 12 to 256 characters with no other rule; it is
only ever held as an Argon2id hash. A change of role, active flag or password increments the
user's `token_version`, which invalidates every token issued before it.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, replace
from datetime import datetime

from onepledge_bank_agent.domain.canonical_json import sha256_hex
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import InvalidValueError
from onepledge_bank_agent.domain.text_rules import ascii_lower, trim

MAX_EMAIL_LENGTH = 254
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256
MAX_DISPLAY_NAME_LENGTH = 100
_LOCAL = r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_EMAIL = re.compile(rf"^(?={_LOCAL}@)(?P<local>{_LOCAL})@(?P<domain>{_LABEL}(?:\.{_LABEL})+)$")
_MAX_LOCAL_LENGTH = 64
_DISPLAY_NAME = re.compile(r"^[^\x00-\x1f\x7f]+$")
FIELD_NAMES = ("display_name", "role", "active", "password")
"""The fields an administrator may change, in the contract's order; the last three revoke tokens."""
_REVOKING = frozenset(FIELD_NAMES[1:])


def normalise_email(text: str) -> str:
    """The stored form of an email: trimmed and ASCII lower cased; `PATTERN_MISMATCH` unless it is an
    address of the form `local@domain` in ASCII, at most 254 characters."""
    value = ascii_lower(trim(text))
    match = _EMAIL.fullmatch(value)
    if len(value) > MAX_EMAIL_LENGTH:
        raise InvalidValueError("email", "TOO_LONG")
    if match is None or len(match["local"]) > _MAX_LOCAL_LENGTH:
        raise InvalidValueError("email", "PATTERN_MISMATCH")
    return value


def email_sha256(email: str) -> str:
    """The SHA-256 of an email's stored form: what login attempts and audit entries carry (SPEC 16.2)."""
    return sha256_hex(email.encode("utf-8"))


def check_password(password: str) -> None:
    """12 to 256 characters; no composition rule (SPEC 16.1)."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidValueError("password", "TOO_SHORT")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise InvalidValueError("password", "TOO_LONG")


def check_display_name(name: str) -> None:
    """1 to 100 characters without a control character."""
    if not name:
        raise InvalidValueError("display_name", "TOO_SHORT")
    if len(name) > MAX_DISPLAY_NAME_LENGTH:
        raise InvalidValueError("display_name", "TOO_LONG")
    if not _DISPLAY_NAME.fullmatch(name):
        raise InvalidValueError("display_name", "PATTERN_MISMATCH")


@dataclass(frozen=True)
class UserProfile:
    """Who a new user is: email, display name and role."""

    email: str
    display_name: str
    role: Role

    def __post_init__(self) -> None:
        """The email and display name keep their rules."""
        normalise_email(self.email)
        check_display_name(self.display_name)


@dataclass(frozen=True)
class UserChange:
    """What an administrator asks to change; None leaves a field as it is. The password is plain text
    until the use case hashes it and is never stored in this form."""

    display_name: str | None = None
    role: Role | None = None
    active: bool | None = None
    password: str | None = None

    def __post_init__(self) -> None:
        """Each given value keeps its rule."""
        if self.display_name is not None:
            check_display_name(self.display_name)
        if self.password is not None:
            check_password(self.password)

    def __repr__(self) -> str:
        """The fields asked for, never the password."""
        return f"UserChange(fields={self.fields()})"

    def fields(self) -> tuple[str, ...]:
        """The names of the fields this change sets, in the contract's order."""
        values = (self.display_name, self.role, self.active, self.password)
        return tuple(name for name, value in zip(FIELD_NAMES, values, strict=True) if value is not None)


@dataclass(frozen=True, repr=False)
class User:
    """A bank user (SPEC 8.2). The password hash never appears in a repr."""

    user_id: uuid.UUID
    email: str
    display_name: str
    role: Role
    active: bool
    token_version: int
    password_hash: str
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        """Emails are stored in their normalised form; the token version is a counter."""
        if normalise_email(self.email) != self.email:
            raise InvalidValueError("email", "PATTERN_MISMATCH")
        check_display_name(self.display_name)
        if self.token_version < 0:
            raise InvalidValueError("token_version", "OUT_OF_RANGE")

    def __repr__(self) -> str:
        """Identifier and role only."""
        return f"User(user_id={self.user_id}, role={self.role.value})"

    @classmethod
    def create(cls, user_id: uuid.UUID, profile: UserProfile, password_hash: str, at: datetime) -> User:
        """A new active user, token version 0."""
        email, name, role = normalise_email(profile.email), profile.display_name, profile.role
        return cls(user_id, email, name, role, True, 0, password_hash, at, at)

    def is_active_admin(self) -> bool:
        """An administrator who can still sign in."""
        return self.active and self.role is Role.ADMIN

    def changed(
        self, change: UserChange, password_hash: str | None, at: datetime
    ) -> tuple[User, tuple[str, ...]]:
        """The user after the change and the names of the fields that differ; a new role, active flag
        or password increments `token_version` (SPEC 16.2)."""
        names: list[str] = []
        updated = self
        if change.display_name is not None and change.display_name != self.display_name:
            updated, names = replace(updated, display_name=change.display_name), [*names, "display_name"]
        if change.role is not None and change.role is not self.role:
            updated, names = replace(updated, role=change.role), [*names, "role"]
        if change.active is not None and change.active is not self.active:
            updated, names = replace(updated, active=change.active), [*names, "active"]
        if password_hash is not None:
            updated, names = replace(updated, password_hash=password_hash), [*names, FIELD_NAMES[3]]
        if not names:
            return self, ()
        revokes = bool(_REVOKING & set(names))
        version = updated.token_version + 1 if revokes else updated.token_version
        return replace(updated, token_version=version, updated_at=at), tuple(names)

    def rehashed(self, password_hash: str, at: datetime) -> User:
        """The same password under new hash parameters (`check_needs_rehash`): tokens stay valid."""
        return replace(self, password_hash=password_hash, updated_at=at)
