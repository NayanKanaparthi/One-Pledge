"""No answer of the API echoes what a caller sent (SPEC 4, 16.6, 21.5; SPEC_DECISIONS 22.1, 35; RUBRIC
SEC-08).

A canary is sent in every field of every request body, in every declared query parameter of every
list, as an unknown parameter name and value, as every path id, as the request id, as a token and
in a trailing slash path. It must not appear in any status line, header or body, no answer is a 500,
and no body names a library, a source file or a SQL fragment. Every 422 detail has only `field` and
`issue`.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest

from bank_testkit.api import ApiHarness, RequestOptions, served_bank
from bank_testkit.contract import bank_contract, operations
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role

pytestmark = pytest.mark.integration
A, C, D = Role.ANALYST, Role.CREDIT_OFFICER, Role.ADMIN
CANARY = "ZQXJ7CANARY9"
LEAKS = re.compile(
    r"Traceback|\.py\b|sqlalchemy|psycopg|pydantic|starlette|fastapi|SELECT |INSERT |/home/", re.I
)
BODIES: dict[str, dict[str, object]] = {
    "login": {"email": "a@harbor.example", "password": "long-enough-phrase"},
    "createRelease": {"facility_id": "00000000-0000-4000-8000-000000000000",
                      "loan_ids": ["00000000-0000-4000-8000-000000000001"], "as_of_date": "2026-09-30"},
    "searchLoans": {"vin": "1HGCM82633A004352", "lender_loan_number": "SAF-1"},
    "reviewAlert": {"action": "SUBMIT_POSITION", "position": "DATA_ERROR", "note": "n"},
    "createUser": {"email": "b@harbor.example", "display_name": "B", "role": "ANALYST",
                   "password": "long-enough-phrase"},
    "updateUser": {"display_name": "B", "role": "ANALYST", "active": True, "password": "long-enough-phrase"},
}  # fmt: skip
ROLE_OF = {"ADMIN": D, "CREDIT_OFFICER": C, "ANALYST": A}
POISON: dict[str, tuple[tuple[str, object], tuple[str, object]]] = {
    "createUser": (("role", "NOT_A_ROLE"), ("email", "not-an-email")),
    "updateUser": (("role", "NOT_A_ROLE"), ("display_name", "")),
}
"""A second field made invalid where the canary alone would be a valid value: a created or changed user
is returned as the contract's `User`, its display name included (SPEC_DECISIONS 146); what this test
holds is that no refusal repeats a value."""


@pytest.fixture(scope="module")
def api(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[ApiHarness]:
    with served_bank(small_data, small_outside) as served:
        yield served


def _role(roles: frozenset[str]) -> Role | None:
    """A role the matrix lets through, so the canary reaches validation; None for a public route."""
    for name in ("CREDIT_OFFICER", "ADMIN", "ANALYST"):
        if name in roles:
            return ROLE_OF[name]
    return None


def _clean(response: httpx2.Response) -> None:
    raw = f"{response.status_code} {response.reason_phrase}\n{response.headers}\n{response.text}"
    assert CANARY not in raw and CANARY.lower() not in raw.lower()
    assert response.status_code < 500, response.text
    assert not LEAKS.search(response.text), response.text
    if response.status_code == 422:
        details = response.json()["error"]["details"]
        assert details and all(set(detail) == {"field", "issue"} for detail in details)


def _poison(operation_id: str, name: str) -> dict[str, object]:
    """The invalid second field for a body field, if the operation needs one."""
    if operation_id not in POISON:
        return {}
    first, second = POISON[operation_id]
    field, value = second if name == first[0] else first
    return {field: value}


def _path(template: str, value: str = CANARY) -> str:
    return re.sub(r"\{[a-z_]+\}", value, template)


def _query_parameters(operation_id: str) -> list[str]:
    for item in bank_contract()["paths"].values():
        for operation in item.values():
            if isinstance(operation, dict) and operation.get("operationId") == operation_id:
                names = [p["name"] for p in operation.get("parameters", []) if p.get("in") == "query"]
                refs = [p["$ref"].rsplit("/", 1)[-1] for p in operation.get("parameters", []) if "$ref" in p]
                return names + [
                    {"Limit": "limit", "Offset": "offset"}[r] for r in refs if r in ("Limit", "Offset")
                ]
    return []


def test_canary_in_every_body_field_is_never_echoed(api: ApiHarness) -> None:
    for operation_id, body in BODIES.items():
        found = next(o for o in operations() if o.operation_id == operation_id)
        role = _role(found.roles)
        path = _path(found.template, "00000000-0000-4000-8000-000000000000")
        for name in body:
            poison = _poison(operation_id, name)
            for value in (CANARY, [CANARY], {CANARY: CANARY}, 12345678901234567890):
                _clean(api.call(found.method, path, role, json={**body, **poison, name: value}))
        _clean(api.call(found.method, path, role, json={**body, CANARY: CANARY}))
        _clean(api.call(found.method, path, role, content=f'{{"{CANARY}": '.encode()))
    _clean(api.login(CANARY, CANARY))
    _clean(api.login(f"{CANARY}@harbor.example", CANARY * 3))
    _clean(api.call("POST", "/v1/loans/search", A, json={"vin": f"{CANARY}AAAAA"}))


def test_canary_in_every_upload_field_and_file_name_is_never_echoed(api: ApiHarness) -> None:
    fields = {
        "facility_id": "00000000-0000-4000-8000-000000000000",
        "kind": "BACK_BOOK",
        "as_of_date": "2026-09-30",
    }
    content = b"Loan #,VIN\nSAF-1,1HGCM82633A004352\n"
    for name in fields:
        options: RequestOptions = {
            "data": {**fields, name: CANARY},
            "files": {"file": ("t.csv", content, "text/csv")},
        }
        _clean(api.call("POST", "/v1/tapes", A, **options))
    named: RequestOptions = {"data": fields, "files": {"file": (f"{CANARY}.csv", content, CANARY)}}
    _clean(api.call("POST", "/v1/tapes", A, **named))
    canary_csv = f"Loan #,VIN\n{CANARY},{CANARY}\n".encode()
    _clean(api.call("POST", "/v1/tapes", A, data=fields, files={"file": ("t.csv", canary_csv, "text/csv")}))


def test_canary_in_every_query_parameter_path_id_and_header_is_never_echoed(api: ApiHarness) -> None:
    for found in operations():
        role = _role(found.roles)
        for name in _query_parameters(found.operation_id):
            _clean(
                api.call(
                    found.method,
                    _path(found.template, "00000000-0000-4000-8000-000000000000"),
                    role,
                    params={name: CANARY},
                )
            )
        if "{" in found.template:
            _clean(api.call(found.method, _path(found.template), role))
        _clean(api.call(found.method, _path(found.template, CANARY), role, params={CANARY: CANARY}))
        _clean(api.call(found.method, _path(found.template, CANARY) + "/", role))
        _clean(api.call(found.method, f"{_path(found.template)}/{CANARY}", role))
    for limit in ("limit", "offset"):
        _clean(api.call("GET", "/v1/loans", A, params={limit: CANARY}))
    _clean(api.call("GET", "/v1/auth/me", None, headers={"Authorization": f"Bearer {CANARY}"}))
    _clean(api.call("GET", "/v1/auth/me", A, headers={"X-Request-ID": CANARY}))
    _clean(api.call("DELETE", f"/v1/loans/{CANARY}", A))
    _clean(api.call("GET", f"/{CANARY}", None))
