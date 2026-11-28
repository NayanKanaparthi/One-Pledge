"""The HTTP rules every route shares (SPEC 16.5, 16.6, 18.1, 18.3; SPEC_DECISIONS 22, 35, 36, 38, 41, 66,
75, 112.8; RUBRIC PRES-04, BANK-10).

Unknown routes, wrong methods and trailing slashes; the request id; security headers on every answer;
repeated headers; query and body validation in the order of SPEC_DECISIONS 66; the body size limit;
the generated documents and CORS; the 500 envelope with exactly one error record; a dependency that
is not reachable; a client that hangs up.
"""

from __future__ import annotations

import asyncio
import dataclasses
import io
import json
import logging
import uuid
from collections.abc import Iterator, MutableMapping
from pathlib import Path
from typing import Any

import httpx2
import pytest
import structlog
from fastapi.testclient import TestClient

from bank_testkit.api import ApiHarness, served_bank
from bank_testkit.contract import problems
from bank_testkit.outside import InProcessOutsideRecords
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import MESSAGES, NotReadyError
from onepledge_bank_agent.infrastructure.logging import configure_logging
from onepledge_bank_agent.infrastructure.serve_settings import ApiTunables
from onepledge_bank_agent.interface.http.app import create_app

pytestmark = pytest.mark.integration
A, C, D = Role.ANALYST, Role.CREDIT_OFFICER, Role.ADMIN
REQUEST_ID = "8f14e45f-ceea-467f-a8f2-5f6f8b6f1b2a"


@pytest.fixture(scope="module")
def api(small_data: Path, small_outside: InProcessOutsideRecords) -> Iterator[ApiHarness]:
    with served_bank(small_data, small_outside) as served:
        yield served


@pytest.fixture
def captured() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging("HARBOR", "INFO", stream)
    yield stream
    structlog.reset_defaults()
    logging.getLogger().handlers = []


def _records(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def _envelope(response: httpx2.Response, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    assert response.headers["Content-Type"] == "application/json"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    body: dict[str, Any] = response.json()
    assert set(body) == {"error"} and body["error"]["code"] == code
    assert body["error"]["message"] == MESSAGES[code] and body["error"]["message"].endswith(".")
    assert body["error"]["request_id"] == response.headers["X-Request-ID"]
    error: dict[str, Any] = body["error"]
    return error


def test_an_unknown_route_a_trailing_slash_and_a_wrong_method_answer_the_envelope(api: ApiHarness) -> None:
    _envelope(api.call("GET", "/v1/nothing-here", A), 404, "NOT_FOUND")
    _envelope(api.call("GET", "/v1/loans/", A), 404, "NOT_FOUND")
    trailing = api.call("GET", "/healthz/", None)
    _envelope(trailing, 404, "NOT_FOUND")
    assert "Location" not in trailing.headers
    wrong = api.call("DELETE", "/v1/tapes", A)
    _envelope(wrong, 405, "METHOD_NOT_ALLOWED")
    assert wrong.headers["Allow"] == "GET, POST"
    assert api.call("PUT", "/v1/users/00000000-0000-4000-8000-000000000000", D).headers["Allow"] == "PATCH"
    assert api.call("POST", "/healthz", None).headers["Allow"] == "GET"


def test_the_request_id_is_echoed_when_canonical_and_replaced_otherwise(api: ApiHarness) -> None:
    echoed = api.call("GET", "/healthz", None, headers={"X-Request-ID": REQUEST_ID})
    assert echoed.headers["X-Request-ID"] == REQUEST_ID
    for sent in (REQUEST_ID.upper(), "{" + REQUEST_ID + "}", REQUEST_ID.replace("-", ""), "x"):
        replaced = api.call("GET", "/healthz", None, headers={"X-Request-ID": sent})
        assert replaced.headers["X-Request-ID"] != sent and uuid.UUID(replaced.headers["X-Request-ID"])
    error = api.call("GET", "/v1/loans", None, headers={"X-Request-ID": REQUEST_ID})
    assert _envelope(error, 401, "UNAUTHENTICATED")["request_id"] == REQUEST_ID


def test_every_answer_carries_the_security_headers(api: ApiHarness) -> None:
    for response in (
        api.call("GET", "/healthz", None),
        api.call("GET", "/v1/facilities", A),
        api.call("GET", "/v1/facilities", None),
        api.call("GET", "/nowhere", None),
    ):
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert uuid.UUID(response.headers["X-Request-ID"])
        assert "server" not in response.headers


def test_repeated_headers_credential_401_others_422_duplicate(api: ApiHarness) -> None:
    token = api.tokens[C]
    twice = [("Authorization", f"Bearer {token}"), ("Authorization", f"Bearer {token}")]
    _envelope(api.client.get("/v1/facilities", headers=twice), 401, "UNAUTHENTICATED")
    ids = [("X-Request-ID", REQUEST_ID), ("X-Request-ID", REQUEST_ID)]
    repeated_id = _envelope(api.client.get("/healthz", headers=ids), 422, "VALIDATION_ERROR")
    assert repeated_id["details"] == [{"field": "X-Request-ID", "issue": "DUPLICATE"}]
    for name, value in (("Content-Type", "application/json"), ("Idempotency-Key", "k")):
        headers = [("Authorization", f"Bearer {token}"), (name, value), (name, value)]
        answer = api.client.post("/v1/loans/search", headers=headers, content=b'{"vin": "1HGCM82633A004352"}')
        assert _envelope(answer, 422, "VALIDATION_ERROR")["details"] == [
            {"field": name, "issue": "DUPLICATE"}
        ]


@pytest.mark.parametrize(
    ("parameters", "field", "issue"),
    [
        ({"limit": "0"}, "limit", "OUT_OF_RANGE"),
        ({"limit": "201"}, "limit", "OUT_OF_RANGE"),
        ({"limit": "abc"}, "limit", "INVALID_INTEGER"),
        ({"limit": "+1"}, "limit", "INVALID_INTEGER"),
        ({"offset": "-1"}, "offset", "OUT_OF_RANGE"),
        ({"offset": "1000001"}, "offset", "OUT_OF_RANGE"),
        ({"state": "locked"}, "state", "INVALID_VALUE"),
        ({"facility_id": "00000000-0000-4000-8000-00000000000A"}, "facility_id", "PATTERN_MISMATCH"),
        ({"surprise": "1"}, "query", "UNKNOWN_PARAMETER"),
    ],
)
def test_query_parameters_follow_one_rule(
    api: ApiHarness, parameters: dict[str, str], field: str, issue: str
) -> None:
    error = _envelope(api.call("GET", "/v1/loans", A, params=parameters), 422, "VALIDATION_ERROR")
    assert error["details"] == [{"field": field, "issue": issue}]


def test_a_malformed_path_id_is_422_and_an_unknown_one_404(api: ApiHarness) -> None:
    malformed = _envelope(api.call("GET", "/v1/loans/NOT-A-UUID", A), 422, "VALIDATION_ERROR")
    assert malformed["details"] == [{"field": "loan_id", "issue": "PATTERN_MISMATCH"}]
    _envelope(api.call("GET", f"/v1/loans/{uuid.uuid4()}", A), 404, "NOT_FOUND")
    _envelope(api.call("GET", f"/v1/tapes/{uuid.uuid4()}/items", A), 404, "NOT_FOUND")


def test_the_health_routes_ignore_their_query_string(api: ApiHarness) -> None:
    assert api.call("GET", "/healthz", None, params={"cache": "1"}).status_code == 200
    assert api.call("GET", "/readyz", None, params={"cache": "1"}).status_code == 200


@pytest.mark.parametrize(
    ("content", "content_type", "detail"),
    [
        (b"{not json", "application/json", {"field": "body", "issue": "INVALID_JSON"}),
        (b'{"vin": "1HGCM82633A004352", "vin": "1HGCM82633A004352"}', "application/json",
         {"field": "body", "issue": "INVALID_JSON"}),
        (b"[]", "application/json", {"field": "body", "issue": "INVALID_JSON"}),
        (b"[" * 40 + b"]" * 40, "application/json", {"field": "body", "issue": "INVALID_JSON"}),
        (b'{"vin": null}', "application/json", {"field": "vin", "issue": "INVALID_TYPE"}),
        (b'{"vin": 17}', "application/json", {"field": "vin", "issue": "INVALID_TYPE"}),
        (b'{"vin": "SHORT"}', "application/json", {"field": "vin", "issue": "PATTERN_MISMATCH"}),
        (b"{}", "application/json", {"field": "body", "issue": "REQUIRED"}),
        (b'{"extra": 1}', "application/json", {"field": "body", "issue": "UNKNOWN_FIELD"}),
        (b'{"vin": "1HGCM82633A004352"}', "text/plain", {"field": "Content-Type", "issue": "INVALID_VALUE"}),
        (b'{"vin": "1HGCM82633A004352"}', None, {"field": "Content-Type", "issue": "REQUIRED"}),
    ],
)  # fmt: skip
def test_a_json_body_is_validated_in_order_and_named_by_field_and_issue_only(
    api: ApiHarness, content: bytes, content_type: str | None, detail: dict[str, str]
) -> None:
    headers = {"Content-Type": content_type} if content_type is not None else {}
    response = api.call("POST", "/v1/loans/search", A, content=content, headers=headers)
    assert _envelope(response, 422, "VALIDATION_ERROR")["details"] == [detail]
    assert problems("searchLoans", response) == []


def test_a_json_body_over_64_kib_is_413_before_it_is_parsed(api: ApiHarness) -> None:
    body = b'{"vin": "' + b"A" * (64 * 1024) + b'"}'
    response = api.call("POST", "/v1/loans/search", A, content=body, headers={"Content-Type": "text/plain"})
    _envelope(response, 413, "VALIDATION_ERROR")


def test_an_unknown_parameter_on_a_json_route_is_refused_with_the_body_keys(api: ApiHarness) -> None:
    response = api.call("POST", "/v1/loans/search", A, json={"vin": "SHORT"}, params={"x": "1"})
    assert _envelope(response, 422, "VALIDATION_ERROR")["details"] == [
        {"field": "query", "issue": "UNKNOWN_PARAMETER"}
    ]


def test_the_generated_documents_exist_only_when_exposed_and_cors_only_when_configured(
    api: ApiHarness,
) -> None:
    assert api.call("GET", "/docs", None).status_code == 404
    assert api.call("GET", "/openapi.json", None).status_code == 404
    assert (
        "access-control-allow-origin"
        not in api.call("GET", "/healthz", None, headers={"Origin": "http://x"}).headers
    )
    tunables = ApiTunables(expose_api_docs=True, cors_allowed_origins=("http://127.0.0.1:3000",))
    with TestClient(create_app(api.services, tunables)) as exposed:
        assert exposed.get("/openapi.json").status_code == 200 and exposed.get("/docs").status_code == 200
        allowed = exposed.get("/healthz", headers={"Origin": "http://127.0.0.1:3000"})
        assert allowed.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"
        assert allowed.headers["Cache-Control"] == "no-store"
        assert (
            "access-control-allow-origin"
            not in exposed.get("/healthz", headers={"Origin": "http://x"}).headers
        )


def test_an_unexpected_error_is_the_500_envelope_and_exactly_one_error_record(
    api: ApiHarness, captured: io.StringIO
) -> None:
    def explode() -> None:
        raise RuntimeError("a message that must never be shown or logged ZQXJ7CANARY9")

    broken = create_app(dataclasses.replace(api.services, ready=explode), api.serve.api)
    with TestClient(broken, raise_server_exceptions=False) as client:
        failed = client.get("/readyz", headers={"X-Request-ID": REQUEST_ID})
        after = client.get("/healthz")
    error = _envelope(failed, 500, "INTERNAL_ERROR")
    assert error["request_id"] == REQUEST_ID and "ZQXJ7CANARY9" not in failed.text
    records = _records(captured)
    errors = [record for record in records if record["level"] == "error"]
    assert len(errors) == 1
    assert errors[0]["request_id"] == REQUEST_ID and errors[0]["error_code"] == "INTERNAL_ERROR"
    assert errors[0]["exception_type"] == "RuntimeError" and errors[0]["http_status"] == 500
    assert "ZQXJ7CANARY9" not in captured.getvalue()
    access = [record for record in records if record["event"] == "http_request"]
    assert [record["http_status"] for record in access] == [500, 200]
    assert access[0]["route"] == "/readyz" and access[1]["request_id"] == after.headers["X-Request-ID"]
    assert access[1]["request_id"] != REQUEST_ID


def test_a_registry_that_is_not_reachable_is_503_dependency_unavailable(
    api: ApiHarness, captured: io.StringIO
) -> None:
    api.agent.doubles.fail_path("/v1/outbox", 503, 3)
    response = api.call("POST", "/v1/registry/sync", C)
    _envelope(response, 503, "DEPENDENCY_UNAVAILABLE")
    assert problems("syncRegistry", response) == []
    failures = [r for r in _records(captured) if r["event"] == "server_error"]
    assert len(failures) == 1 and failures[0]["error_code"] == "DEPENDENCY_UNAVAILABLE"
    assert failures[0]["request_id"] == response.headers["X-Request-ID"]


def test_readyz_is_503_not_ready_when_the_schema_is_not_ready(api: ApiHarness) -> None:
    def not_ready() -> None:
        raise NotReadyError

    with TestClient(create_app(dataclasses.replace(api.services, ready=not_ready), api.serve.api)) as client:
        response = client.get("/readyz")
    _envelope(response, 503, "NOT_READY")
    assert problems("readiness", response) == []


def test_a_client_that_hangs_up_mid_upload_is_one_info_record_and_nothing_else(
    api: ApiHarness, captured: io.StringIO
) -> None:
    boundary = b"cut-off"
    head = b'--cut-off\r\nContent-Disposition: form-data; name="kind"\r\n\r\nBACK'
    messages: list[MutableMapping[str, Any]] = [
        {"type": "http.request", "body": head, "more_body": True},
        {"type": "http.disconnect"},
    ]
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
        "path": "/v1/tapes", "raw_path": b"/v1/tapes", "query_string": b"", "root_path": "",
        "headers": [(b"authorization", f"Bearer {api.tokens[A]}".encode()),
                    (b"content-type", b"multipart/form-data; boundary=" + boundary)],
        "client": ("127.0.0.1", 50000), "server": ("testserver", 80),
    }  # fmt: skip
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> MutableMapping[str, Any]:
        return messages.pop(0) if messages else {"type": "http.disconnect"}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    asyncio.run(api.app(scope, receive, send))
    records = _records(captured)
    assert sent == []
    assert [r["event"] for r in records if r["event"] in ("client_disconnected", "http_request")] == [
        "client_disconnected"
    ]
    assert not [r for r in records if r["level"] == "error"]
