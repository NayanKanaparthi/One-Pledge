"""`UserRepository` and `LoginAttemptRepository`: users by id and email, administrators, and the attempts
the rate limit counts (SPEC 16.2, SPEC_DECISIONS 140)."""

from __future__ import annotations

import uuid
from dataclasses import replace

import pytest

from bank_testkit.backends import PortWorld
from bank_testkit.memory.access import memory_user
from bank_testkit.parity import parity
from bank_testkit.records import at
from onepledge_bank_agent.application.read_models import Window
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.login_policy import LoginAttempt, LoginOutcome
from onepledge_bank_agent.domain.store_errors import UNIQUE, StoreRefusedError
from onepledge_bank_agent.domain.users import User

EMAIL_HASH = "a" * 64
OTHER_HASH = "b" * 64
SECOND_HASH = "$argon2id$v=19$m=65536,t=3,p=4$y"


def add_users(ports: PortWorld, *users: User) -> None:
    with ports.units() as unit:
        for user in users:
            unit.access.users.add(user)
        unit.commit()


def user(role: Role, email: str, active: bool = True) -> User:
    return replace(memory_user(uuid.uuid4(), role, at(1), email), active=active)


class TestUsers:
    @parity("UserRepository.add", "UserRepository.get", "UserRepository.by_email")
    def test_a_user_reads_back_by_id_and_by_its_exact_email(self, ports: PortWorld) -> None:
        made = user(Role.CREDIT_OFFICER, "officer@harbor.example")
        add_users(ports, made)
        with ports.units() as unit:
            by_id = unit.access.users.get(made.user_id, for_update=True)
            by_email = unit.access.users.by_email("officer@harbor.example")
            assert unit.access.users.by_email("Officer@harbor.example") is None  # compared as stored
            assert unit.access.users.get(uuid.uuid4()) is None
        assert by_id == made and by_email == made

    @parity("UserRepository.add")
    def test_a_second_user_with_the_same_email_is_refused(self, ports: PortWorld) -> None:
        add_users(ports, user(Role.ANALYST, "same@harbor.example"))
        with pytest.raises(StoreRefusedError) as refused, ports.units() as unit:
            unit.access.users.add(user(Role.ADMIN, "same@harbor.example"))
            unit.commit()
        assert refused.value.refusal == UNIQUE

    @parity("UserRepository.save", "UserRepository.get")
    def test_save_stores_every_mutable_field_and_keeps_the_email(self, ports: PortWorld) -> None:
        made = user(Role.ANALYST, "ann@harbor.example")
        add_users(ports, made)
        changed = replace(
            made,
            display_name="Ann B",
            role=Role.CREDIT_OFFICER,
            active=False,
            token_version=3,
            updated_at=at(9),
            password_hash=SECOND_HASH,
        )
        with ports.units() as unit:
            unit.access.users.save(changed)
            unit.commit()
        with ports.units() as unit:
            assert unit.access.users.get(made.user_id) == changed

    @parity("UserRepository.page")
    def test_a_page_of_users_is_ordered_by_email_with_its_total(self, ports: PortWorld) -> None:
        made = [user(Role.ANALYST, f"{name}@harbor.example") for name in ("carol", "alice", "Bob".lower())]
        add_users(ports, *made)
        with ports.units() as unit:
            everyone = unit.access.users.page(Window(200, 0))
            second = unit.access.users.page(Window(1, 1))
        emails = [u.email for u in everyone.items]
        assert emails == sorted(emails) and "alice@harbor.example" in emails
        assert everyone.total == len(made) + 1  # the world's own analyst
        assert second.total == everyone.total and second.items == everyone.items[1:2]

    @parity("UserRepository.active_admins")
    def test_active_admins_are_the_active_users_with_the_admin_role_in_id_order(
        self, ports: PortWorld
    ) -> None:
        first, second = user(Role.ADMIN, "a1@harbor.example"), user(Role.ADMIN, "a2@harbor.example")
        add_users(ports, first, second, user(Role.ADMIN, "a3@harbor.example", active=False))
        add_users(ports, user(Role.CREDIT_OFFICER, "o@harbor.example"))
        with ports.units() as unit:
            found = unit.access.users.active_admins(for_update=True)
            unit.commit()
        assert found == sorted([first.user_id, second.user_id])


class TestLoginAttempts:
    @parity("LoginAttemptRepository.add", "LoginAttemptRepository.failures_for_email")
    def test_failures_for_an_email_are_its_failed_attempts_after_the_time_oldest_first(
        self, ports: PortWorld
    ) -> None:
        attempts = [
            LoginAttempt(EMAIL_HASH, "127.0.0.1", LoginOutcome.FAILED, at(3)),
            LoginAttempt(EMAIL_HASH, "127.0.0.1", LoginOutcome.FAILED, at(1)),
            LoginAttempt(EMAIL_HASH, "127.0.0.1", LoginOutcome.RATE_LIMITED, at(4)),  # never counted
            LoginAttempt(EMAIL_HASH, "127.0.0.1", LoginOutcome.SUCCEEDED, at(5)),
            LoginAttempt(OTHER_HASH, "127.0.0.1", LoginOutcome.FAILED, at(2)),
            LoginAttempt(EMAIL_HASH, "10.0.0.9", LoginOutcome.FAILED, at(6)),
        ]
        with ports.units() as unit:
            for attempt in attempts:
                unit.access.login_attempts.add(attempt)
            unit.commit()
        with ports.units() as unit:
            assert unit.access.login_attempts.failures_for_email(EMAIL_HASH, at(0)) == [at(1), at(3), at(6)]
            assert unit.access.login_attempts.failures_for_email(EMAIL_HASH, at(3)) == [at(6)]
            assert unit.access.login_attempts.failures_for_email("c" * 64, at(0)) == []

    @parity("LoginAttemptRepository.add", "LoginAttemptRepository.failures_from_address")
    def test_failures_from_an_address_count_every_email(self, ports: PortWorld) -> None:
        with ports.units() as unit:
            for minute, email in ((1, EMAIL_HASH), (2, OTHER_HASH)):
                unit.access.login_attempts.add(
                    LoginAttempt(email, "10.1.2.3", LoginOutcome.FAILED, at(minute))
                )
            unit.access.login_attempts.add(
                LoginAttempt(EMAIL_HASH, "10.1.2.3", LoginOutcome.RATE_LIMITED, at(3))
            )
            unit.access.login_attempts.add(LoginAttempt(EMAIL_HASH, "::1", LoginOutcome.FAILED, at(4)))
            unit.commit()
        with ports.units() as unit:
            assert unit.access.login_attempts.failures_from_address("10.1.2.3", at(0)) == [at(1), at(2)]
            assert unit.access.login_attempts.failures_from_address("::1", at(0)) == [at(4)]
            assert unit.access.login_attempts.failures_from_address("10.1.2.3", at(2)) == []

    @parity("LoginAttemptRepository.hold")
    def test_held_keys_let_the_unit_count_and_record_and_are_free_again_after_it(
        self, ports: PortWorld
    ) -> None:
        for ending in ("rollback", "commit"):
            with ports.units() as unit:
                unit.access.login_attempts.hold(EMAIL_HASH, "10.9.8.7")
                assert unit.access.login_attempts.failures_for_email(EMAIL_HASH, at(0)) == []
                unit.access.login_attempts.add(
                    LoginAttempt(EMAIL_HASH, "10.9.8.7", LoginOutcome.FAILED, at(1))
                )
                if ending == "commit":
                    unit.commit()
        with ports.units() as unit:  # held again by a later unit: nothing is still held
            unit.access.login_attempts.hold(EMAIL_HASH, "10.9.8.7")
            assert unit.access.login_attempts.failures_from_address("10.9.8.7", at(0)) == [at(1)]

    @parity("LoginAttemptRepository.add", "LoginAttemptRepository.last_success")
    def test_the_last_success_is_the_latest_succeeded_attempt_of_the_email(self, ports: PortWorld) -> None:
        with ports.units() as unit:
            assert unit.access.login_attempts.last_success(EMAIL_HASH) is None
            for minute in (2, 7, 4):
                unit.access.login_attempts.add(
                    LoginAttempt(EMAIL_HASH, "127.0.0.1", LoginOutcome.SUCCEEDED, at(minute))
                )
            unit.access.login_attempts.add(LoginAttempt(EMAIL_HASH, "127.0.0.1", LoginOutcome.FAILED, at(9)))
            unit.access.login_attempts.add(
                LoginAttempt(OTHER_HASH, "127.0.0.1", LoginOutcome.SUCCEEDED, at(11))
            )
            unit.commit()
        with ports.units() as unit:
            assert unit.access.login_attempts.last_success(EMAIL_HASH) == at(7)
