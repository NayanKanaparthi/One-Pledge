"""`Login` and `AuthenticateRequest` on the memory store with an injected clock (SPEC 16.1, 16.2, 17.1).

The hasher is a fake with the port's behaviour (a hash never contains the password; a hash of old
parameters asks to be replaced); the token issuer is the real HS256 one, which does no I/O.
"""

from __future__ import annotations

import hashlib
import uuid

import pytest

from bank_testkit.memory.access import OLD_HASH, FakeHasher
from bank_testkit.world import World
from onepledge_bank_agent.application.login import AuthenticateRequest, Login, LoginCommand
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.users import CreateUser, CreateUserCommand
from onepledge_bank_agent.domain.enums import AuditAction, AuditOutcome, Role
from onepledge_bank_agent.domain.errors import (
    InvalidCredentialsError,
    LoginRateLimitedError,
    UnauthenticatedError,
)
from onepledge_bank_agent.domain.login_policy import UNKNOWN_ADDRESS, LoginLimits
from onepledge_bank_agent.domain.users import User, UserChange, UserProfile
from onepledge_bank_agent.infrastructure.security.token_issuer import JwtTokenIssuer

pytestmark = pytest.mark.unit
SIGNING_KEY = "unit-test-key-of-at-least-32-bytes-long"
PHRASE = "a-long-enough-phrase"


class Bank:
    """A world with the access use cases wired to it."""

    def __init__(self, limits: LoginLimits | None = None) -> None:
        self.world = World()
        self.hasher = FakeHasher()
        self.issuer = JwtTokenIssuer(SIGNING_KEY, "HARBOR", 900)
        runtime = self.world.runtime
        self.login = Login(self.world.units, (self.hasher, self.issuer), limits or LoginLimits(), runtime)
        self.authenticate = AuthenticateRequest(self.world.units, self.issuer, self.world.clock)
        self.create = CreateUser(self.world.units, self.hasher, runtime)

    def user(self, role: Role = Role.ANALYST, email: str | None = None) -> User:
        address = email or f"{role.value.lower()}-{uuid.uuid4().hex[:6]}@harbor.example"
        profile = UserProfile(address, "Test User", role)
        return self.create.execute(CreateUserCommand(profile, PHRASE, Requester.command_line()))

    def sign_in(self, email: str, password: str = PHRASE, address: str | None = "10.0.0.1") -> str:
        return self.login.execute(LoginCommand(email, password, address, "req-1")).access_token


def test_a_successful_login_issues_a_token_records_the_attempt_and_audits_the_user() -> None:
    bank = Bank()
    user = bank.user()
    result = bank.login.execute(LoginCommand(f"  {user.email.upper()} ", PHRASE, "10.0.0.1", "req-1"))
    assert result.expires_in == 900 and result.user.user_id == user.user_id
    found = bank.authenticate.execute(result.access_token, "req-2")
    assert found.user.user_id == user.user_id and found.requester.request_id == "req-2"
    entry = bank.world.audit(AuditAction.LOGIN_SUCCEEDED)[-1]
    assert entry.object_id == user.user_id and entry.outcome is AuditOutcome.SUCCESS
    assert entry.detail == {"email_sha256": hashlib.sha256(user.email.encode()).hexdigest()}
    assert [a.outcome.value for a in bank.world.store.state.login_attempts] == ["SUCCEEDED"]
    assert "LoginResult(" in repr(result) and result.access_token not in repr(result)


def test_unknown_wrong_and_inactive_all_raise_invalid_credentials_and_unknown_checks_the_dummy() -> None:
    bank = Bank()
    user, inactive = bank.user(), bank.user()
    bank.world.store.state.users[inactive.user_id] = inactive.changed(
        UserChange(active=False), None, bank.world.clock.now()
    )[0]
    for email, password in (
        (user.email, "wrong-phrase-here"),
        ("nobody@harbor.example", PHRASE),
        (inactive.email, PHRASE),
    ):
        with pytest.raises(InvalidCredentialsError):
            bank.sign_in(email, password)
    assert bank.hasher.dummy_checks == 1
    reasons = [entry.detail["reason"] for entry in bank.world.audit(AuditAction.LOGIN_FAILED)]
    assert reasons == ["WRONG_PASSWORD", "UNKNOWN_USER", "INACTIVE_USER"]
    unknown = bank.world.audit(AuditAction.LOGIN_FAILED)[1]
    assert unknown.object_id is None and unknown.actor.user_id is None
    assert "nobody" not in str(unknown.detail)


def test_the_email_limit_counts_failures_since_the_last_success_and_refuses_before_the_password() -> None:
    bank = Bank()
    user = bank.user()
    for _ in range(4):
        with pytest.raises(InvalidCredentialsError):
            bank.sign_in(user.email, "wrong-phrase-here")
    bank.sign_in(user.email)  # a success: earlier failures no longer count
    bank.world.clock.advance(1)
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            bank.sign_in(user.email, "wrong-phrase-here")
    bank.world.clock.advance(60)
    with pytest.raises(LoginRateLimitedError) as refused:
        bank.sign_in(user.email)
    assert refused.value.retry_after == 900 - 60
    limited = bank.world.audit(AuditAction.LOGIN_RATE_LIMITED)[-1]
    assert limited.detail["retry_after"] == 840 and limited.outcome is AuditOutcome.DENIED
    with pytest.raises(LoginRateLimitedError):
        bank.sign_in(user.email)  # a refused attempt is recorded but does not extend the wait
    bank.world.clock.advance(840)
    assert bank.sign_in(user.email)


def test_the_address_limit_counts_every_email_from_one_address() -> None:
    bank = Bank(LoginLimits(per_email=50, per_address=3))
    for n in range(3):
        with pytest.raises(InvalidCredentialsError):
            bank.sign_in(f"person-{n}@harbor.example", "wrong-phrase-here", "192.0.2.7")
    user = bank.user()
    with pytest.raises(LoginRateLimitedError):
        bank.sign_in(user.email, PHRASE, "192.0.2.7")
    assert bank.sign_in(user.email, PHRASE, "192.0.2.8")
    bank.sign_in(user.email, PHRASE, None)
    assert bank.world.store.state.login_attempts[-1].client_addr == UNKNOWN_ADDRESS


def test_a_hash_made_with_old_parameters_is_replaced_on_success() -> None:
    bank = Bank()
    user = bank.user()
    stored = bank.world.store.state.users[user.user_id]
    bank.world.store.state.users[user.user_id] = stored.rehashed(
        OLD_HASH + stored.password_hash.split("$", 1)[1], stored.updated_at
    )
    bank.sign_in(user.email)
    assert bank.world.store.state.users[user.user_id].password_hash.startswith("fake$")
    assert bank.world.store.state.users[user.user_id].token_version == stored.token_version


@pytest.mark.parametrize(
    "change",
    [
        UserChange(role=Role.CREDIT_OFFICER),
        UserChange(active=False),
        UserChange(None, None, None, "another-long-phrase"),
    ],
)
def test_a_token_is_refused_once_its_user_changed_role_active_or_password(change: UserChange) -> None:
    bank = Bank()
    user = bank.user()
    token = bank.sign_in(user.email)
    stored = bank.world.store.state.users[user.user_id]
    bank.world.store.state.users[user.user_id] = stored.changed(change, "fake$x", bank.world.clock.now())[0]
    with pytest.raises(UnauthenticatedError):
        bank.authenticate.execute(token, None)


def test_a_token_is_refused_when_its_role_differs_from_the_stored_role_even_at_the_same_version() -> None:
    """SPEC 16.2: the user must have the same role as the token, checked on its own, not only through
    the token version (a role written without a version bump, by any path, still revokes)."""
    bank = Bank()
    user = bank.user(Role.ANALYST)
    token = bank.sign_in(user.email)
    stored = bank.world.store.state.users[user.user_id]
    bank.world.store.state.users[user.user_id] = User(
        stored.user_id,
        stored.email,
        stored.display_name,
        Role.CREDIT_OFFICER,
        stored.active,
        stored.token_version,
        stored.password_hash,
        stored.created_at,
        stored.updated_at,
    )
    with pytest.raises(UnauthenticatedError):
        bank.authenticate.execute(token, None)
    bank.world.store.state.users[user.user_id] = stored
    assert bank.authenticate.execute(token, None).user.role is Role.ANALYST


def test_an_expired_token_is_refused_by_the_injected_clock_after_the_leeway() -> None:
    bank = Bank()
    token = bank.sign_in(bank.user().email)
    bank.world.clock.advance(904)
    assert bank.authenticate.execute(token, None)
    bank.world.clock.advance(1)
    with pytest.raises(UnauthenticatedError):
        bank.authenticate.execute(token, None)


@pytest.mark.parametrize("token", [None, "", "not-a-token"])
def test_a_missing_or_malformed_token_is_refused(token: str | None) -> None:
    with pytest.raises(UnauthenticatedError):
        Bank().authenticate.execute(token, None)


def test_a_token_of_a_user_who_no_longer_exists_is_refused() -> None:
    bank = Bank()
    user = bank.user()
    token = bank.sign_in(user.email)
    del bank.world.store.state.users[user.user_id]
    with pytest.raises(UnauthenticatedError):
        bank.authenticate.execute(token, None)
