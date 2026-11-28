"""The login rate limit holds under concurrency (SPEC 16.2; WP4 review 1, limitation 1).

Sixteen sign-ins start at the same instant on threads of their own, each on its own database
connection, through the `Login` the API serves. However they interleave, no more failures are let
through to the password check than the limit allows: at most 5 wrong passwords for one email are
answered `INVALID_CREDENTIALS`, the rest `LOGIN_RATE_LIMITED`; the same for one address.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from bank_testkit.api import ApiHarness, served_bank
from bank_testkit.database import pairs
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.application.login import LoginCommand
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import InvalidCredentialsError, LoginRateLimitedError

pytestmark = pytest.mark.integration
ATTEMPTS = 16
LIMIT = 5
ADDRESS = "198.51.100.7"


@pytest.fixture(scope="module")
def api(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[ApiHarness]:
    limits = {"LOGIN_MAX_FAILURES_PER_EMAIL": str(LIMIT), "LOGIN_MAX_FAILURES_PER_ADDRESS": str(LIMIT)}
    with served_bank(small_data, small_outside, environment=limits) as served:
        yield served


def _together(attempt: Callable[[int], LoginCommand], api: ApiHarness) -> list[str]:
    """Run the attempts at once; the code each one ended with."""
    start = threading.Barrier(ATTEMPTS)

    def run(number: int) -> str:
        command = attempt(number)
        start.wait()
        try:
            api.services.login.execute(command)
        except (InvalidCredentialsError, LoginRateLimitedError) as error:
            return error.code
        return "SIGNED_IN"

    with ThreadPoolExecutor(ATTEMPTS) as pool:
        return list(pool.map(run, range(ATTEMPTS)))


def _failures_from(api: ApiHarness, address: str) -> int:
    query = (
        "SELECT 'n', count(*) FROM login_attempts WHERE client_addr = %s::inet "
        "AND NOT succeeded AND NOT rate_limited"
    )
    return int(next(iter(pairs(api.agent.database, query, (address,)).values())))


def test_concurrent_wrong_passwords_for_one_email_pass_the_limit_at_most_five_times(api: ApiHarness) -> None:
    user = api.add_user(Role.CREDIT_OFFICER)
    codes = _together(lambda n: LoginCommand(user.email, f"wrong-phrase-{n:02d}", f"203.0.113.{n}"), api)
    assert codes.count("INVALID_CREDENTIALS") == LIMIT
    assert codes.count("LOGIN_RATE_LIMITED") == ATTEMPTS - LIMIT
    with pytest.raises(LoginRateLimitedError):
        api.services.login.execute(LoginCommand(user.email, api.passwords[user.user_id], "203.0.113.99"))


def test_concurrent_wrong_logins_from_one_address_pass_the_limit_at_most_five_times(api: ApiHarness) -> None:
    codes = _together(
        lambda n: LoginCommand(f"person-{n:02d}@harbor.example", "wrong-phrase-x", ADDRESS), api
    )
    assert codes.count("INVALID_CREDENTIALS") == LIMIT
    assert codes.count("LOGIN_RATE_LIMITED") == ATTEMPTS - LIMIT
    assert _failures_from(api, ADDRESS) == LIMIT
