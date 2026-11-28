"""`ListUsers`, `CreateUser`, `UpdateUser`: administration of one bank's users (SPEC 16.1, 18.2).

Who may call them is decided before (`AccessPolicy` at the interface; the command line is the
operator of the bank's own server). `UpdateUser` holds the two rules of SPEC 18.2 that name a
person rather than a role: the last active administrator cannot be deactivated or demoted
(`LastAdminError`), and an administrator cannot change their own role (refused and audited as
`ACCESS_DENIED`, SPEC_DECISIONS 141). Every change is audited with the names of the fields that
changed and the resulting role and active flag, never a value typed (SPEC 17.2, SPEC_DECISIONS 107).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from onepledge_bank_agent.application.access_ports import PasswordHasher
from onepledge_bank_agent.application.authorisation import Authoriser
from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.ports import UnitOfWork, UnitOfWorkFactory
from onepledge_bank_agent.application.read_models import Page, Window
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.runtime import Runtime
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.audit import AuditDraft
from onepledge_bank_agent.domain.canonical_json import JsonValue
from onepledge_bank_agent.domain.enums import AuditAction, AuditObjectType, AuditOutcome, Role
from onepledge_bank_agent.domain.errors import LastAdminError, NotFoundError, UserEmailTakenError
from onepledge_bank_agent.domain.store_errors import UNIQUE, StoreRefusedError
from onepledge_bank_agent.domain.users import FIELD_NAMES, User, UserChange, UserProfile, check_password


class ListUsers:
    """A page of the bank's users, ordered by email."""

    def __init__(self, units: UnitOfWorkFactory) -> None:
        self._units = units

    def execute(self, window: Window) -> Page[User]:
        """The page."""
        with self._units() as unit:
            return unit.access.users.page(window)


@dataclass(frozen=True, repr=False)
class CreateUserCommand:
    """A new user's profile and first password, and who asks."""

    profile: UserProfile
    password: str
    requester: Requester

    def __repr__(self) -> str:
        """The password is never shown."""
        return f"CreateUserCommand(role={self.profile.role.value})"


def _audit(action: AuditAction, user: User, changed: tuple[str, ...], requester: Requester) -> AuditDraft:
    """`USER_CREATED` or `USER_UPDATED`: the changed field names, the resulting role and active flag."""
    detail: dict[str, JsonValue] = {
        "changed": list(changed),
        "role": user.role.value,
        "active": user.active,
        **requester.detail(),
    }
    return AuditDraft(
        action,
        requester.actor,
        AuditObjectType.USER,
        user.user_id,
        AuditOutcome.SUCCESS,
        detail,
        requester.request_id,
    )


class CreateUser:
    """Adds an active user with an Argon2id hash of the first password."""

    def __init__(self, units: UnitOfWorkFactory, hasher: PasswordHasher, runtime: Runtime) -> None:
        self._units = units
        self._hasher = hasher
        self._clock, self._ids, self._log = runtime.clock, runtime.ids, runtime.log

    def execute(self, command: CreateUserCommand) -> User:
        """The new user; `UserEmailTakenError` when the email is in use."""
        check_password(command.password)
        user = User.create(
            self._ids.new_id(), command.profile, self._hasher.hash(command.password), self._clock.now()
        )
        try:
            with self._units() as unit:
                if unit.access.users.by_email(user.email) is not None:
                    raise UserEmailTakenError
                unit.access.users.add(user)
                unit.record(_audit(AuditAction.USER_CREATED, user, FIELD_NAMES, command.requester))
                unit.commit()
        except StoreRefusedError as error:
            if error.refusal == UNIQUE:  # another administrator took the email at the same moment
                raise UserEmailTakenError from None
            raise
        self._log.info(LogEvent.USER_CREATED, user_id=str(user.user_id), role=user.role.value)
        return user


@dataclass(frozen=True)
class UpdateUserCommand:
    """Which user, what to change, and who asks."""

    user_id: uuid.UUID
    change: UserChange
    requester: Requester


class UpdateUser:
    """Changes a user's name, role, active flag or password; a change of the last three revokes their
    tokens (SPEC 16.2)."""

    def __init__(
        self, units: UnitOfWorkFactory, hasher: PasswordHasher, authoriser: Authoriser, runtime: Runtime
    ) -> None:
        self._units = units
        self._hasher = hasher
        self._authoriser = authoriser
        self._clock, self._log = runtime.clock, runtime.log

    def execute(self, command: UpdateUserCommand) -> User:
        """The user after the change."""
        change = command.change
        password_hash = self._hasher.hash(change.password) if change.password is not None else None
        updated = self._apply(command, password_hash)
        if updated is None:
            self._authoriser.refuse(command.requester, Operation.UPDATE_USER)
        self._log.info(LogEvent.USER_UPDATED, user_id=str(updated.user_id), role=updated.role.value)
        return updated

    def _apply(self, command: UpdateUserCommand, password_hash: str | None) -> User | None:
        """The changed user, stored and audited; None, with nothing written, for an administrator's own
        role, which is refused and audited by the caller."""
        with self._units() as unit:
            user = unit.access.users.get(command.user_id, for_update=True)
            if user is None:
                raise NotFoundError
            if self._changes_own_role(command, user):
                return None
            self._keep_an_admin(unit, user, command.change)
            updated, changed = user.changed(command.change, password_hash, self._clock.now())
            unit.access.users.save(updated)
            unit.record(_audit(AuditAction.USER_UPDATED, updated, changed, command.requester))
            unit.commit()
        return updated

    @staticmethod
    def _changes_own_role(command: UpdateUserCommand, user: User) -> bool:
        """An administrator asking for another role for themselves (SPEC 18.2)."""
        role = command.change.role
        return command.requester.actor.user_id == user.user_id and role is not None and role is not user.role

    @staticmethod
    def _keep_an_admin(unit: UnitOfWork, user: User, change: UserChange) -> None:
        """`LastAdminError` when the change would leave no active administrator (SPEC 18.2)."""
        demoted = change.role is not None and change.role is not Role.ADMIN
        if not user.is_active_admin() or not (demoted or change.active is False):
            return
        if unit.access.users.active_admins(for_update=True) == [user.user_id]:
            raise LastAdminError
