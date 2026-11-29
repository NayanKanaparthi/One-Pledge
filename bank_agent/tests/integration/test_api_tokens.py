"""Access tokens over HTTP: what they carry, and every way a token that is not current is refused
(SPEC 16.2, 21.5; RUBRIC SEC-04).

The bank agent runs on an injected clock, so expiry and the 5 second leeway are tested by moving the
clock, never by waiting. Every refusal is 401 `UNAUTHENTICATED` with `WWW-Authenticate: Bearer`.
"""

from __future__ import annotations

import base64
import json
import uuid
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import jwt
import pytest

from bank_testkit.api import ApiHarness, new_secret, served_bank
from bank_testkit.memory.clocks import ManualClock
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.tokens import TokenClaims
from onepledge_bank_agent.domain.users import User
from onepledge_bank_agent.infrastructure.security.token_issuer import JwtTokenIssuer

pytestmark = pytest.mark.integration
A, C, D = Role.ANALYST, Role.CREDIT_OFFICER, Role.ADMIN


@pytest.fixture(scope="module")
def clock() -> ManualClock:
    return ManualClock()


@pytest.fixture(scope="module")
def api(clock: ManualClock, small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[ApiHarness]:
    with served_bank(small_data, small_outside, clock=clock) as served:
        yield served


def _claims(token: str) -> dict[str, Any]:
    payload = token.split(".")[1]
    decoded: dict[str, Any] = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    return decoded


def _me(api: ApiHarness, token: str) -> int:
    response = api.client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    if response.status_code == 401:
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"
        assert response.headers["WWW-Authenticate"] == "Bearer"
    return response.status_code


def _fresh(api: ApiHarness, role: Role = A) -> tuple[User, str]:
    user = api.add_user(role)
    return user, api.sign_in(user)


def _signed(payload: dict[str, Any], key: str, algorithm: str = "HS256") -> str:
    return jwt.encode(payload, key, algorithm=algorithm)


def test_a_token_carries_the_claims_of_spec_16_2_and_lives_900_seconds(api: ApiHarness) -> None:
    user, token = _fresh(api)
    claims = _claims(token)
    assert set(claims) == {"iss", "aud", "sub", "role", "tv", "iat", "nbf", "exp", "jti"}
    assert claims["iss"] == "onepledge-bank-agent" and claims["aud"] == "HARBOR"
    assert (
        claims["sub"] == str(user.user_id)
        and claims["role"] == "ANALYST"
        and claims["tv"] == user.token_version
    )
    assert claims["exp"] - claims["iat"] == 900 and claims["nbf"] == claims["iat"]
    assert uuid.UUID(claims["jti"]).version == 4
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    assert _me(api, token) == 200


def test_an_expired_token_is_refused_by_the_injected_clock_and_the_leeway_is_5_seconds(
    api: ApiHarness, clock: ManualClock
) -> None:
    _, token = _fresh(api)
    clock.advance(900 + 4)  # past `exp`, inside the 5 second leeway
    assert _me(api, token) == 200
    clock.advance(1)
    assert _me(api, token) == 401
    _, later = _fresh(api)
    clock.advance(-20)
    assert _me(api, later) == 401  # issued 20 seconds after the clock now stands: not yet valid
    clock.advance(20)
    assert _me(api, later) == 200


def test_a_changed_signature_alg_none_and_a_tampered_claim_are_refused(api: ApiHarness) -> None:
    _, token = _fresh(api)
    header, payload, signature = token.split(".")
    flipped = signature[:-1] + ("A" if signature[-1] != "A" else "B")
    assert _me(api, f"{header}.{payload}.{flipped}") == 401
    none_header = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').rstrip(b"=").decode()
    assert _me(api, f"{none_header}.{payload}.") == 401
    raised = {**_claims(token), "role": "CREDIT_OFFICER"}
    forged = base64.urlsafe_b64encode(json.dumps(raised).encode()).rstrip(b"=").decode()
    assert _me(api, f"{header}.{forged}.{signature}") == 401
    assert _me(api, "") == 401 and _me(api, "not.a.token") == 401


def test_a_token_of_another_secret_another_bank_or_another_algorithm_is_refused(
    api: ApiHarness, clock: ManualClock
) -> None:
    user, token = _fresh(api)
    claims = _claims(token)
    secret = api.serve.require_jwt_secret()
    assert _me(api, _signed(claims, new_secret())) == 401
    assert _me(api, _signed({**claims, "aud": "NORTHGATE"}, secret)) == 401
    northgate = JwtTokenIssuer(new_secret(), "NORTHGATE", 900)
    at = clock.now()
    other = TokenClaims(user.user_id, A, user.token_version, at, at + timedelta(seconds=900), uuid.uuid4())
    assert _me(api, northgate.issue(other)) == 401
    assert _me(api, _signed(claims, secret, "HS512")) == 401
    assert _me(api, _signed({**claims, "iss": "someone-else"}, secret)) == 401
    assert _me(api, _signed(claims, secret)) == 200  # the same claims, signed right, pass


@pytest.mark.parametrize("claim", ["iss", "aud", "exp", "iat", "nbf", "sub", "role", "tv", "jti"])
def test_a_token_without_a_required_claim_is_refused(api: ApiHarness, claim: str) -> None:
    _, token = _fresh(api)
    claims = {key: value for key, value in _claims(token).items() if key != claim}
    assert _me(api, _signed(claims, api.serve.require_jwt_secret())) == 401


def test_a_role_password_or_active_change_invalidates_every_token_of_the_user(api: ApiHarness) -> None:
    api.refresh()
    for change in ({"role": "CREDIT_OFFICER"}, {"password": "another-long-phrase"}, {"active": False}):
        user, token = _fresh(api)
        assert _me(api, token) == 200
        changed = api.call("PATCH", f"/v1/users/{user.user_id}", D, json=change)
        assert changed.status_code == 200, changed.text
        assert _me(api, token) == 401
    user, token = _fresh(api)
    renamed = api.call("PATCH", f"/v1/users/{user.user_id}", D, json={"display_name": "Renamed"})
    assert renamed.status_code == 200 and _me(api, token) == 200  # a name is not a credential


def test_the_authorization_header_must_be_one_bearer_token(api: ApiHarness) -> None:
    _, token = _fresh(api)
    repeated = api.client.get("/v1/auth/me", headers=[("Authorization", f"Bearer {token}")] * 2)
    assert repeated.status_code == 401 and repeated.headers["WWW-Authenticate"] == "Bearer"
    basic = api.client.get("/v1/auth/me", headers={"Authorization": f"Basic {token}"})
    assert basic.status_code == 401
    lower = api.client.get("/v1/auth/me", headers={"Authorization": f"bearer {token}"})
    assert lower.status_code == 200
