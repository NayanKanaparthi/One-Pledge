"""Login over HTTP: one answer for every wrong sign in, the rate limit and what is recorded (SPEC 16.1,
16.2, 17.1; RUBRIC SEC-03, SEC-06).

The bank agent runs on an injected clock so the window of the rate limit is crossed by moving the
clock. Each test signs in as users of its own, so the per email counts never mix.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest

from bank_testkit.api import ApiHarness, served_bank
from bank_testkit.contract import problems
from bank_testkit.database import BankDatabase, pairs
from bank_testkit.memory.clocks import ManualClock
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role

pytestmark = pytest.mark.integration
A, D = Role.ANALYST, Role.ADMIN
WINDOW = 900


@pytest.fixture(scope="module")
def clock() -> ManualClock:
    return ManualClock()


@pytest.fixture(scope="module")
def api(clock: ManualClock, small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[ApiHarness]:
    with served_bank(small_data, small_outside, clock=clock) as served:
        yield served


def _without_request_id(response: httpx2.Response) -> dict[str, Any]:
    body: dict[str, Any] = response.json()
    body["error"].pop("request_id")
    return body


def _audit(database: BankDatabase, action: str) -> list[dict[str, Any]]:
    query = (
        "SELECT seq, json_build_object('object', object_id, 'actor', actor_type, 'detail', detail)::text "
        "FROM audit_log WHERE action = %s ORDER BY seq"
    )
    return [json.loads(text) for text in pairs(database, query, (action,)).values()]


def test_a_wrong_password_an_unknown_email_and_an_inactive_user_get_the_same_401(api: ApiHarness) -> None:
    known = api.add_user(A)
    wrong = api.login(known.email, "not-the-right-phrase")
    unknown = api.login("nobody-at-all@harbor.example", "not-the-right-phrase")
    inactive = api.add_user(A)
    api.refresh()
    assert api.call("PATCH", f"/v1/users/{inactive.user_id}", D, json={"active": False}).status_code == 200
    stopped = api.login(inactive.email, api.passwords[inactive.user_id])
    for response in (wrong, unknown, stopped):
        assert response.status_code == 401 and problems("login", response) == []
        assert "WWW-Authenticate" not in response.headers
    assert _without_request_id(wrong) == _without_request_id(unknown) == _without_request_id(stopped)
    assert wrong.json()["error"] == {
        "code": "INVALID_CREDENTIALS",
        "message": "The email or password is incorrect.",
        "request_id": wrong.headers["X-Request-ID"],
    }


def test_the_email_is_trimmed_and_lower_cased(api: ApiHarness) -> None:
    user = api.add_user(A)
    response = api.login(f"  {user.email.upper()}  ", api.passwords[user.user_id])
    assert response.status_code == 200 and response.json()["user"]["email"] == user.email


def test_login_rate_limit_from_the_sixth_failure_on_even_the_right_password_until_the_window_passes(
    api: ApiHarness, clock: ManualClock
) -> None:
    user = api.add_user(A)
    answers = [api.login(user.email, f"wrong-phrase-number-{n}").status_code for n in range(5)]
    assert answers == [401] * 5
    limited = api.login(user.email, "wrong-phrase-number-6")
    right = api.login(user.email, api.passwords[user.user_id])
    for response in (limited, right):
        assert response.status_code == 429 and response.json()["error"]["code"] == "LOGIN_RATE_LIMITED"
        assert 1 <= int(response.headers["Retry-After"]) <= WINDOW and problems("login", response) == []
    clock.advance(int(right.headers["Retry-After"]))
    assert api.login(user.email, api.passwords[user.user_id]).status_code == 200
    assert api.login(user.email, "wrong-again-after").status_code == 401  # a success starts a new count


def test_every_attempt_is_one_row_and_one_audit_entry_with_the_email_hash_only(api: ApiHarness) -> None:
    database = api.agent.database
    user = api.add_user(A)
    before = {action: len(_audit(database, action)) for action in ("LOGIN_SUCCEEDED", "LOGIN_FAILED")}
    rows_before = int(next(iter(pairs(database, "SELECT 'n', count(*) FROM login_attempts").values())))
    assert api.login(user.email, api.passwords[user.user_id]).status_code == 200
    assert api.login(user.email, "a-wrong-sign-in-phrase").status_code == 401
    assert api.login("unknown-person@harbor.example", "a-wrong-sign-in-phrase").status_code == 401
    succeeded, failed = _audit(database, "LOGIN_SUCCEEDED"), _audit(database, "LOGIN_FAILED")
    assert len(succeeded) == before["LOGIN_SUCCEEDED"] + 1 and len(failed) == before["LOGIN_FAILED"] + 2
    digest = hashlib.sha256(user.email.encode()).hexdigest()
    assert succeeded[-1]["object"] == str(user.user_id) and succeeded[-1]["actor"] == "USER"
    assert failed[-2]["object"] == str(user.user_id) and failed[-2]["detail"]["email_sha256"] == digest
    assert failed[-1]["object"] is None and failed[-1]["actor"] == "SYSTEM"
    rows = int(next(iter(pairs(database, "SELECT 'n', count(*) FROM login_attempts").values())))
    assert rows == rows_before + 3
    dump = json.dumps(
        [_audit(database, a) for a in ("LOGIN_SUCCEEDED", "LOGIN_FAILED", "LOGIN_RATE_LIMITED")]
    )
    attempts = pairs(database, "SELECT attempt_id, row_to_json(login_attempts)::text FROM login_attempts")
    for text in (dump, *attempts.values()):
        assert "unknown-person" not in text and user.email not in text and "wrong-sign-in" not in text


def test_passwords_are_stored_as_argon2id_hashes_with_the_spec_parameters(api: ApiHarness) -> None:
    hashes = pairs(api.agent.database, "SELECT user_id, password_hash FROM users")
    assert hashes and all(value.startswith("$argon2id$v=19$m=65536,t=3,p=4$") for value in hashes.values())
    assert not any(password in value for value in hashes.values() for password in api.passwords.values())


def test_the_address_limit_counts_failures_of_every_email_from_one_client(
    small_data: Path, small_outside: InProcessOutsideRecords
) -> None:
    variables = {"LOGIN_MAX_FAILURES_PER_ADDRESS": "3", "LOGIN_MAX_FAILURES_PER_EMAIL": "50"}
    with served_bank(small_data, small_outside, environment=variables) as api:
        answers = [api.login(f"person-{n}@harbor.example", "a-wrong-phrase-1").status_code for n in range(3)]
        assert answers == [401, 401, 401]
        other = api.add_user(A)
        blocked = api.login(other.email, api.passwords[other.user_id])
        assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) >= 1
        assert len(_audit(api.agent.database, "LOGIN_RATE_LIMITED")) == 1
