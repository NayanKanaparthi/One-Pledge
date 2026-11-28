"""`MemoryUsers` and `MemoryLoginAttempts`: the user and login attempt ports of the memory unit of work.

They refuse what PostgreSQL refuses (a second user with an email, SPEC_DECISIONS 92) and order as
the SQL repositories order; the port tests of `tests/ports/test_access_ports.py` hold the two to
the same behaviour.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from onepledge_bank_agent.application.read_models import Page, Window
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.login_policy import LoginAttempt, LoginOutcome
from onepledge_bank_agent.domain.store_errors import UNIQUE, StoreRefusedError
from onepledge_bank_agent.domain.users import User

if TYPE_CHECKING:
    from bank_testkit.memory.stores import MemoryState


class MemoryUsers:
    """Users by id; emails unique."""

    def __init__(self, state: MemoryState) -> None:
        self._state = state

    def get(self, user_id: uuid.UUID, *, for_update: bool = False) -> User | None:
        return self._state.users.get(user_id)

    def by_email(self, email: str) -> User | None:
        return next((user for user in self._state.users.values() if user.email == email), None)

    def add(self, user: User) -> None:
        if user.user_id in self._state.users or self.by_email(user.email) is not None:
            raise StoreRefusedError(UNIQUE, "23505", "users_email_key")
        self._state.users[user.user_id] = user

    def save(self, user: User) -> None:
        held = self._state.users.get(user.user_id)
        if held is not None:  # email and creation time never change, as the SQL update leaves them
            kept = User(
                user.user_id,
                held.email,
                user.display_name,
                user.role,
                user.active,
                user.token_version,
                user.password_hash,
                held.created_at,
                user.updated_at,
            )
            self._state.users[user.user_id] = kept

    def page(self, window: Window) -> Page[User]:
        ordered = sorted(self._state.users.values(), key=lambda user: (user.email, str(user.user_id)))
        return Page(tuple(ordered[window.offset : window.offset + window.limit]), len(ordered), window)

    def active_admins(self, *, for_update: bool = False) -> list[uuid.UUID]:
        return sorted(user.user_id for user in self._state.users.values() if user.is_active_admin())


class MemoryLoginAttempts:
    """Attempts in the order they were recorded."""

    def __init__(self, state: MemoryState) -> None:
        self._state = state

    def hold(self, email_sha256: str, client_addr: str) -> None:
        # Unit tests drive the memory store from one thread, so no other unit can interleave; the keys
        # are kept so a test can see which ones a unit held.
        self._state.login_holds.append((email_sha256, client_addr))

    def add(self, attempt: LoginAttempt) -> None:
        self._state.login_attempts.append(attempt)

    def failures_for_email(self, email_sha256: str, since: datetime) -> list[datetime]:
        return sorted(
            attempt.at
            for attempt in self._state.login_attempts
            if attempt.outcome is LoginOutcome.FAILED
            and attempt.email_sha256 == email_sha256
            and attempt.at > since
        )

    def failures_from_address(self, client_addr: str, since: datetime) -> list[datetime]:
        return sorted(
            attempt.at
            for attempt in self._state.login_attempts
            if attempt.outcome is LoginOutcome.FAILED
            and attempt.client_addr == client_addr
            and attempt.at > since
        )

    def last_success(self, email_sha256: str) -> datetime | None:
        times = [
            attempt.at
            for attempt in self._state.login_attempts
            if attempt.outcome is LoginOutcome.SUCCEEDED and attempt.email_sha256 == email_sha256
        ]
        return max(times, default=None)


def memory_user(user_id: uuid.UUID, role: Role, at: datetime, email: str | None = None) -> User:
    """An active user as `bank_testkit.database.insert_user` writes one, for the memory store."""
    address = email or f"{role.value.lower()}-{user_id.hex[:8]}@harbor.example"
    return User(
        user_id,
        address,
        f"Test {role.value.title()}",
        role,
        True,
        0,
        "$argon2id$v=19$m=65536,t=3,p=4$x",
        at,
        at,
    )


OLD_HASH = "old$"


class FakeHasher:
    """The `PasswordHasher` port without the cost of Argon2id: a SHA-256 behind a marker (never the
    password itself); a hash that starts with `OLD_HASH` asks to be replaced."""

    def __init__(self) -> None:
        self.dummy_checks = 0

    def hash(self, password: str) -> str:
        return "fake$" + hashlib.sha256(password.encode()).hexdigest()

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash.split("$", 1)[1] == hashlib.sha256(password.encode()).hexdigest()

    def verify_against_dummy(self, password: str) -> None:
        self.dummy_checks += 1

    def needs_rehash(self, password_hash: str) -> bool:
        return password_hash.startswith(OLD_HASH)
