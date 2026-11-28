"""Every cell of the permission matrix of SPEC 18.2 over HTTP, with real tokens (SPEC 16.3, 21.5).

The matrix below is written out from the SPEC table, row by row, independently of `AccessPolicy`; a
row of the table that one route serves twice (an upload by kind, a review by action) is two rows here.
Each cell sends a request that an allowed role gets past authorisation with (an unknown id, a body
that fails validation, or a real read), so an allowed cell is anything but 401 and 403, a refused
cell is 403 `FORBIDDEN` with one `ACCESS_DENIED` entry naming the user and the route template, and
every protected row without a token is 401 `UNAUTHENTICATED` with `WWW-Authenticate: Bearer`.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from bank_testkit.api import ApiHarness, RequestOptions, served_bank
from bank_testkit.contract import operations, problems
from bank_testkit.database import pairs
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role

pytestmark = pytest.mark.integration
A, C, D = Role.ANALYST, Role.CREDIT_OFFICER, Role.ADMIN
READERS, OFFICER, EVERYONE, OVERSIGHT, ADMIN = {A, C}, {C}, {A, C, D}, {C, D}, {D}
UNKNOWN = "00000000-0000-4000-8000-000000000000"
CSV = b"loan_number,vin\n1,1HGCM82633A004352\n"


def _form(kind: str) -> RequestOptions:
    fields = {"facility_id": UNKNOWN, "kind": kind, "as_of_date": "2026-09-30"}
    return {"data": fields, "files": {"file": ("tape.csv", CSV, "text/csv")}}


@dataclass(frozen=True)
class Row:
    """One row of the SPEC 18.2 table: a request and the roles that may make it."""

    name: str
    operation_id: str
    request: tuple[str, str]
    allowed: frozenset[Role]
    options: RequestOptions


def _row(name: str, operation_id: str, request: str, allowed: set[Role], body: object = None) -> Row:
    method, path = request.split(" ", 1)
    options: RequestOptions = {"json": body} if body is not None else {}
    return Row(name, operation_id, (method, path), frozenset(allowed), options)


RELEASE_BODY = {"facility_id": UNKNOWN, "loan_ids": [UNKNOWN], "as_of_date": "2026-09-30"}
MATRIX = (
    _row("me", "getCurrentUser", "GET /v1/auth/me", EVERYONE),
    _row("facilities", "listFacilities", "GET /v1/facilities", READERS),
    Row("upload back book", "uploadTape", ("POST", "/v1/tapes"), frozenset(READERS), _form("BACK_BOOK")),
    Row("upload pledge", "uploadTape", ("POST", "/v1/tapes"), frozenset(READERS), _form("PLEDGE")),
    Row("upload release", "uploadTape", ("POST", "/v1/tapes"), frozenset(OFFICER), _form("RELEASE")),
    _row("tapes", "listTapes", "GET /v1/tapes", READERS),
    _row("tape", "getTape", f"GET /v1/tapes/{UNKNOWN}", READERS),
    _row("tape items", "listTapeItems", f"GET /v1/tapes/{UNKNOWN}/items", READERS),
    _row("retry", "retryTape", f"POST /v1/tapes/{UNKNOWN}/retry", OFFICER),
    _row("release", "createRelease", "POST /v1/releases", OFFICER, RELEASE_BODY),
    _row("loans", "listLoans", "GET /v1/loans", READERS),
    _row("search", "searchLoans", "POST /v1/loans/search", READERS, {"vin": "1HGCM82633A004352"}),
    _row("loan", "getLoan", f"GET /v1/loans/{UNKNOWN}", READERS),
    _row("lineage", "getLoanLineage", f"GET /v1/loans/{UNKNOWN}/lineage", READERS),
    _row("resubmit", "resubmitLoan", f"POST /v1/loans/{UNKNOWN}/resubmit", OFFICER),
    _row("alerts", "listAlerts", "GET /v1/alerts", READERS),
    _row("alert", "getAlert", f"GET /v1/alerts/{UNKNOWN}", READERS),
    _row("start review", "reviewAlert", f"POST /v1/alerts/{UNKNOWN}/review", READERS,
         {"action": "START_REVIEW"}),
    _row("submit position", "reviewAlert", f"POST /v1/alerts/{UNKNOWN}/review", OFFICER,
         {"action": "SUBMIT_POSITION", "position": "DATA_ERROR"}),
    _row("certificates", "listCertificates", "GET /v1/certificates", READERS),
    _row("certificate", "getCertificate", f"GET /v1/certificates/{UNKNOWN}", READERS),
    _row("integrity", "getIntegrity", "GET /v1/integrity", EVERYONE),
    _row("verify", "runDeepVerification", "POST /v1/integrity/verify", OVERSIGHT),
    _row("sync", "syncRegistry", "POST /v1/registry/sync", OVERSIGHT),
    _row("audit log", "listAuditLog", "GET /v1/audit-log", OVERSIGHT),
    _row("users", "listUsers", "GET /v1/users", ADMIN),
    _row("create user", "createUser", "POST /v1/users", ADMIN, {"email": "x@harbor.example"}),
    _row("update user", "updateUser", f"PATCH /v1/users/{UNKNOWN}", ADMIN, {"display_name": "X"}),
)  # fmt: skip
PUBLIC = (
    ("login", "POST", "/v1/auth/login"),
    ("liveness", "GET", "/healthz"),
    ("readiness", "GET", "/readyz"),
)
CELLS = [(row, role) for row in MATRIX for role in Role]


@pytest.fixture(scope="module")
def api(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[ApiHarness]:
    with served_bank(small_data, small_outside) as served:
        yield served


def _denials(api: ApiHarness) -> list[dict[str, object]]:
    query = (
        "SELECT seq, json_build_object('actor', actor_user_id, 'detail', detail)::text FROM audit_log "
        "WHERE action = 'ACCESS_DENIED' ORDER BY seq"
    )
    return [json.loads(text) for text in pairs(api.agent.database, query).values()]


def test_the_matrix_rows_cover_every_protected_operation_of_the_contract() -> None:
    protected = {found.operation_id for found in operations() if "PUBLIC" not in found.roles}
    assert {row.operation_id for row in MATRIX} == protected
    assert {name for name, _, _ in PUBLIC} == {f.operation_id for f in operations() if "PUBLIC" in f.roles}


@pytest.mark.parametrize(("row", "role"), CELLS, ids=[f"{row.name}-{role.value}" for row, role in CELLS])
def test_permission_matrix_cell(api: ApiHarness, row: Row, role: Role) -> None:
    before = len(_denials(api))
    response = api.call(*row.request, role, **row.options)
    assert problems(row.operation_id, response) == []
    denials = _denials(api)
    if role in row.allowed:
        assert response.status_code not in (401, 403), response.text
        assert len(denials) == before
        return
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert len(denials) == before + 1
    template = next(found.template for found in operations() if found.operation_id == row.operation_id)
    detail = denials[-1]["detail"]
    assert denials[-1]["actor"] == str(api.users[role].user_id)
    assert isinstance(detail, dict) and (detail["method"], detail["route"]) == (row.request[0], template)


@pytest.mark.parametrize("row", MATRIX, ids=[row.name for row in MATRIX])
def test_permission_matrix_without_a_token_is_401(api: ApiHarness, row: Row) -> None:
    response = api.call(*row.request, None, **row.options)
    assert response.status_code == 401 and response.json()["error"]["code"] == "UNAUTHENTICATED"
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert problems(row.operation_id, response) == []


@pytest.mark.parametrize(("name", "method", "path"), PUBLIC)
def test_permission_matrix_public_rows_need_no_token(
    api: ApiHarness, name: str, method: str, path: str
) -> None:
    if name == "login":
        response = api.login("nobody@harbor.example", "a-wrong-sign-in-phrase")
        assert response.status_code == 401 and response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    else:
        response = api.call(method, path, None)
        assert response.status_code == 200
    assert problems(name, response) == []


def test_an_admin_cannot_change_their_own_role_or_deactivate_the_last_admin(api: ApiHarness) -> None:
    me = api.users[D].user_id
    before = len(_denials(api))
    own_role = api.call("PATCH", f"/v1/users/{me}", D, json={"role": "ANALYST"})
    assert own_role.status_code == 403 and own_role.json()["error"]["code"] == "FORBIDDEN"
    assert len(_denials(api)) == before + 1
    last = api.call("PATCH", f"/v1/users/{me}", D, json={"active": False})
    assert last.status_code == 409 and last.json()["error"]["code"] == "LAST_ADMIN"
    assert problems("updateUser", own_role) == [] and problems("updateUser", last) == []
    assert api.call("GET", "/v1/auth/me", D).status_code == 200


def test_permission_matrix_refusal_happens_before_the_body_is_read(api: ApiHarness) -> None:
    """An unauthorised caller learns nothing about the body (SPEC_DECISIONS 66), not even that it is not
    JSON."""
    response = api.call("POST", "/v1/users", A, content=b"{not json", headers={"Content-Type": "text/plain"})
    assert response.status_code == 403
    unauthenticated = api.call("POST", "/v1/releases", None, content=b"x" * 70_000)
    assert unauthenticated.status_code == 401
    assert uuid.UUID(unauthenticated.headers["X-Request-ID"])
