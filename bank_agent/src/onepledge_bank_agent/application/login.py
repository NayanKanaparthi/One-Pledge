"""`Login` and `AuthenticateRequest`: an email and password become a short-lived token, and a token
becomes the requester of one call (SPEC 16.1, 16.2).

Login checks the rate limit before it looks at the password, verifies against a fixed dummy hash
when the email is unknown, answers an unknown email, a wrong password and an inactive user with the
same error, and records every attempt (one `login_attempts` row and one audit entry, each with the
email's SHA-256, never the email or the password). A token is accepted only while it is current by
the clock and its user is still active with the same role and token version.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from onepledge_bank_agent.application.access_ports import PasswordHasher, TokenIssuer
from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.ports import Clock, UnitOfWork, UnitOfWorkFactory
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.runtime import Runtime
from onepledge_bank_agent.domain.audit import Actor, AuditDraft
from onepledge_bank_agent.domain.enums import AuditAction, AuditObjectType, AuditOutcome
from onepledge_bank_agent.domain.errors import (
    InvalidCredentialsError,
    LoginRateLimitedError,
    UnauthenticatedError,
)
from onepledge_bank_agent.domain.login_policy import LoginAttempt, LoginLimits, LoginOutcome, client_address
from onepledge_bank_agent.domain.tokens import TokenClaims
from onepledge_bank_agent.domain.users import User, email_sha256, normalise_email

UNKNOWN_USER, WRONG_PASSWORD, INACTIVE_USER = "UNKNOWN_USER", "WRONG_PASSWORD", "INACTIVE_USER"


@dataclass(frozen=True, repr=False)
class LoginCommand:
    """An email and password as typed, the client's address and the request id."""

    email: str
    password: str
    client_addr: str | None
    request_id: str | None = None

    def __repr__(self) -> str:
        """Nothing typed is shown."""
        return "LoginCommand(***)"


@dataclass(frozen=True, repr=False)
class LoginResult:
    """The signed token, its lifetime in seconds and the user it names."""

    access_token: str
    expires_in: int
    user: User

    def __repr__(self) -> str:
        """The token is never shown."""
        return f"LoginResult(user={self.user!r})"


@dataclass(frozen=True)
class _Attempt:
    """One attempt as it is recorded."""

    email_hash: str
    address: str
    now: datetime
    request_id: str | None


class Login:
    """Signs a user in, or refuses with one error for every reason that is not the rate limit."""

    def __init__(
        self,
        units: UnitOfWorkFactory,
        security: tuple[PasswordHasher, TokenIssuer],
        limits: LoginLimits,
        runtime: Runtime,
    ) -> None:
        self._units = units
        self._hasher, self._issuer = security
        self._limits = limits
        self._clock, self._ids, self._log = runtime.clock, runtime.ids, runtime.log

    def execute(self, command: LoginCommand) -> LoginResult:
        """The token of the user; `LoginRateLimitedError` or `InvalidCredentialsError` otherwise.

        Counting, the password check and recording the attempt happen in one transaction that holds
        the email's and the address's locks (`LoginAttemptRepository.hold`), so attempts at the same
        instant are counted one after another and no more than the limit reach the password check."""
        email = normalise_email(command.email)
        address, now = client_address(command.client_addr), self._clock.now()
        attempt = _Attempt(email_sha256(email), address, now, command.request_id)
        with self._units() as unit:
            found = unit.access.login_attempts
            found.hold(attempt.email_hash, attempt.address)
            last = found.last_success(attempt.email_hash)
            by_email = found.failures_for_email(
                attempt.email_hash, self._limits.email_since(attempt.now, last)
            )
            by_address = found.failures_from_address(attempt.address, self._limits.address_since(attempt.now))
            user = unit.access.users.by_email(email)
            wait = self._limits.retry_after(by_email, by_address, attempt.now)
            if wait is not None:
                self._refuse(unit, attempt, user, LoginOutcome.RATE_LIMITED, {"retry_after": wait})
                raise LoginRateLimitedError(wait)
            reason = self._check(user, command.password)
            if reason is not None or user is None:
                self._refuse(unit, attempt, user, LoginOutcome.FAILED, {"reason": reason or UNKNOWN_USER})
                raise InvalidCredentialsError
            return self._succeed(unit, attempt, user, command.password)

    def _check(self, user: User | None, password: str) -> str | None:
        """Why the credentials do not sign in, or None; one verification runs in every case."""
        if user is None:
            self._hasher.verify_against_dummy(password)
            return UNKNOWN_USER
        if not self._hasher.verify(user.password_hash, password):
            return WRONG_PASSWORD
        return None if user.active else INACTIVE_USER

    def _refuse(
        self,
        unit: UnitOfWork,
        attempt: _Attempt,
        user: User | None,
        outcome: LoginOutcome,
        facts: dict[str, str | int],
    ) -> None:
        """A FAILED or RATE_LIMITED attempt, committed with its audit entry as the system actor; the
        commit releases the locks."""
        limited = outcome is LoginOutcome.RATE_LIMITED
        action = AuditAction.LOGIN_RATE_LIMITED if limited else AuditAction.LOGIN_FAILED
        unit.access.login_attempts.add(
            LoginAttempt(attempt.email_hash, attempt.address, outcome, attempt.now)
        )
        unit.record(self._entry(action, Actor.system(), user, attempt, facts))
        unit.commit()
        event = LogEvent.LOGIN_RATE_LIMITED if limited else LogEvent.LOGIN_FAILED
        self._log.warning(event, user_id=str(user.user_id) if user is not None else None)

    def _succeed(self, unit: UnitOfWork, attempt: _Attempt, user: User, password: str) -> LoginResult:
        """Record the success, replace a hash made with old parameters, and issue the token."""
        current = unit.access.users.get(user.user_id, for_update=True)
        if current is None or current.token_version != user.token_version or not current.active:
            raise InvalidCredentialsError  # changed by an administrator while signing in
        if self._hasher.needs_rehash(current.password_hash):
            current = current.rehashed(self._hasher.hash(password), attempt.now)
            unit.access.users.save(current)
        unit.access.login_attempts.add(
            LoginAttempt(attempt.email_hash, attempt.address, LoginOutcome.SUCCEEDED, attempt.now)
        )
        actor = Actor.user(current.user_id, current.role)
        unit.record(self._entry(AuditAction.LOGIN_SUCCEEDED, actor, current, attempt, {}))
        unit.commit()
        lifetime = self._issuer.lifetime_seconds
        claims = TokenClaims(
            current.user_id,
            current.role,
            current.token_version,
            attempt.now,
            attempt.now + timedelta(seconds=lifetime),
            self._ids.new_id(),
        )
        self._log.info(LogEvent.LOGIN_SUCCEEDED, user_id=str(current.user_id), role=current.role.value)
        return LoginResult(self._issuer.issue(claims), lifetime, current)

    @staticmethod
    def _entry(
        action: AuditAction, actor: Actor, user: User | None, attempt: _Attempt, facts: dict[str, str | int]
    ) -> AuditDraft:
        """The audit entry of an attempt: object the user when the email names one (SPEC_DECISIONS 53.14)."""
        outcomes = {
            AuditAction.LOGIN_SUCCEEDED: AuditOutcome.SUCCESS,
            AuditAction.LOGIN_FAILED: AuditOutcome.FAILURE,
        }
        detail = {"email_sha256": attempt.email_hash, **facts}
        object_id = user.user_id if user is not None else None
        outcome = outcomes.get(action, AuditOutcome.DENIED)
        return AuditDraft(action, actor, AuditObjectType.USER, object_id, outcome, detail, attempt.request_id)


@dataclass(frozen=True)
class Authenticated:
    """The requester of a call and the user behind it, as stored now."""

    requester: Requester
    user: User


class AuthenticateRequest:
    """Turns the bearer token of a call into its requester (SPEC 16.2, verification on every request)."""

    def __init__(self, units: UnitOfWorkFactory, issuer: TokenIssuer, clock: Clock) -> None:
        self._units = units
        self._issuer = issuer
        self._clock = clock

    def execute(self, token: str | None, request_id: str | None) -> Authenticated:
        """The requester; `UnauthenticatedError` for a missing, invalid, expired or stale token."""
        if not token:
            raise UnauthenticatedError
        claims = self._issuer.decode(token)
        claims.require_current(self._clock.now())
        with self._units() as unit:
            user = unit.access.users.get(claims.user_id)
        if not self._still_valid(user, claims) or user is None:
            raise UnauthenticatedError
        return Authenticated(Requester(Actor.user(user.user_id, user.role), request_id), user)

    @staticmethod
    def _still_valid(user: User | None, claims: TokenClaims) -> bool:
        """Active, with the role and token version the token was issued for."""
        return (
            user is not None
            and user.active
            and user.role is claims.role
            and user.token_version == claims.token_version
        )
