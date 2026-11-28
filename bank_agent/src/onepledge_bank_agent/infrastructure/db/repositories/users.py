"""`SqlUserRepository` and `SqlLoginAttemptRepository`: `users` and `login_attempts`."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, func, insert, select, update
from sqlalchemy.orm import Session

from onepledge_bank_agent.application.read_models import Page, Window
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.login_policy import LoginAttempt, LoginOutcome
from onepledge_bank_agent.domain.users import User
from onepledge_bank_agent.infrastructure.db.models import LoginAttemptRow, UserRow

_MUTABLE = ("display_name", "role", "active", "token_version", "password_hash", "updated_at")


def user_from_row(row: UserRow) -> User:
    """A stored user."""
    return User(
        row.user_id,
        row.email,
        row.display_name,
        Role(row.role),
        row.active,
        row.token_version,
        row.password_hash,
        row.created_at,
        row.updated_at,
    )


def _values(user: User) -> dict[str, object]:
    return {
        "user_id": user.user_id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role.value,
        "active": user.active,
        "token_version": user.token_version,
        "password_hash": user.password_hash,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }


class SqlUserRepository:
    """User rows; never deleted (the `OP008` guard)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: uuid.UUID, *, for_update: bool = False) -> User | None:
        """One user, optionally locked."""
        statement = select(UserRow).where(UserRow.user_id == user_id)
        if for_update:
            statement = statement.with_for_update()
        row = self._session.execute(statement).scalar_one_or_none()
        return user_from_row(row) if row is not None else None

    def by_email(self, email: str) -> User | None:
        """The user with this stored email, compared byte for byte (`COLLATE "C"`)."""
        row = self._session.execute(select(UserRow).where(UserRow.email == email)).scalar_one_or_none()
        return user_from_row(row) if row is not None else None

    def add(self, user: User) -> None:
        """Insert a user; a taken email is refused by the unique key."""
        self._session.execute(insert(UserRow), [_values(user)])

    def save(self, user: User) -> None:
        """Store the mutable columns."""
        values = _values(user)
        self._session.execute(
            update(UserRow).where(UserRow.user_id == user.user_id).values({n: values[n] for n in _MUTABLE})
        )

    def page(self, window: Window) -> Page[User]:
        """Users by email, then id."""
        total = self._session.execute(select(func.count()).select_from(UserRow)).scalar_one()
        statement = (
            select(UserRow).order_by(UserRow.email, UserRow.user_id).limit(window.limit).offset(window.offset)
        )
        users = tuple(user_from_row(row) for row in self._session.execute(statement).scalars())
        return Page(users, total, window)

    def active_admins(self, *, for_update: bool = False) -> list[uuid.UUID]:
        """Active administrators by id, locked in id order when asked."""
        statement = (
            select(UserRow.user_id)
            .where(UserRow.role == Role.ADMIN.value, UserRow.active.is_(True))
            .order_by(UserRow.user_id)
        )
        if for_update:
            statement = statement.with_for_update()
        return list(self._session.execute(statement).scalars())


class SqlLoginAttemptRepository:
    """One row per sign-in attempt; the app role may insert and read, nothing else."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def hold(self, email_sha256: str, client_addr: str) -> None:
        """Two transaction-scoped advisory locks, the email's first and then the address's, so two
        attempts can never wait for each other in a cycle; the commit or rollback releases them."""
        for key in (f"onepledge:login:email:{email_sha256}", f"onepledge:login:address:{client_addr}"):
            self._session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))

    def add(self, attempt: LoginAttempt) -> None:
        """Insert the attempt."""
        self._session.execute(
            insert(LoginAttemptRow),
            [
                {
                    "email_sha256": attempt.email_sha256,
                    "client_addr": attempt.client_addr,
                    "succeeded": attempt.outcome is LoginOutcome.SUCCEEDED,
                    "rate_limited": attempt.outcome is LoginOutcome.RATE_LIMITED,
                    "at": attempt.at,
                }
            ],
        )

    def _failures(self, *where: ColumnElement[bool]) -> list[datetime]:
        statement = (
            select(LoginAttemptRow.at)
            .where(LoginAttemptRow.succeeded.is_(False), LoginAttemptRow.rate_limited.is_(False), *where)
            .order_by(LoginAttemptRow.at, LoginAttemptRow.attempt_id)
        )
        return list(self._session.execute(statement).scalars())

    def failures_for_email(self, email_sha256: str, since: datetime) -> list[datetime]:
        """FAILED attempts for the email hash after `since`."""
        return self._failures(LoginAttemptRow.email_sha256 == email_sha256, LoginAttemptRow.at > since)

    def failures_from_address(self, client_addr: str, since: datetime) -> list[datetime]:
        """FAILED attempts from the address after `since`."""
        return self._failures(LoginAttemptRow.client_addr == client_addr, LoginAttemptRow.at > since)

    def last_success(self, email_sha256: str) -> datetime | None:
        """The latest SUCCEEDED attempt for the email hash."""
        statement = select(func.max(LoginAttemptRow.at)).where(
            LoginAttemptRow.email_sha256 == email_sha256, LoginAttemptRow.succeeded.is_(True)
        )
        latest: datetime | None = self._session.execute(statement).scalar_one()
        return latest
