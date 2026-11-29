"""The pure rules of the HTTP layer, without a server (SPEC 16.6, 18.3; SPEC_DECISIONS 22.7, 37, 38, 75):
query parameters, request models and their issue codes, the streaming upload reader, and the mapping
of business errors to statuses and codes.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import MutableMapping
from typing import Any

import pytest
from pydantic import ValidationError
from starlette.requests import Request

from onepledge_bank_agent.domain.dependency_errors import (
    RegistryIntegrityBrokenError,
    RegistryRejectedError,
    RegistryUnavailableError,
)
from onepledge_bank_agent.domain.enums import LoanState
from onepledge_bank_agent.domain.errors import (
    MESSAGES,
    AlertTransitionInvalidError,
    DomainError,
    ErrorDetail,
    LoginRateLimitedError,
    NotFoundError,
    PositionAlreadyRecordedError,
    UnauthenticatedError,
    ValidationFailedError,
)
from onepledge_bank_agent.domain.store_errors import StoreUnavailableError
from onepledge_bank_agent.domain.tape_file import MAX_TAPE_BYTES
from onepledge_bank_agent.interface.http import models
from onepledge_bank_agent.interface.http.bodies import validation_details
from onepledge_bank_agent.interface.http.errors import (
    STATUS,
    BodyTooLargeError,
    MethodNotAllowedError,
    failure_of,
)
from onepledge_bank_agent.interface.http.query import QueryParameters, path_id
from onepledge_bank_agent.interface.http.uploads import UploadForm, UploadTooLargeError, read_upload

pytestmark = pytest.mark.unit
BOUNDARY = "b0undary"


def _details(error: ValidationFailedError) -> list[tuple[str, str]]:
    return [(detail.field, detail.issue) for detail in error.details]


def test_query_parameters_name_each_problem_once_and_an_unknown_one_alone() -> None:
    query = QueryParameters(
        [("limit", "0"), ("limit", "5"), ("state", "LOCKED"), ("offset", "x")], ("limit", "offset", "state")
    )
    assert query.choice("state", LoanState) is LoanState.LOCKED
    query.window()
    with pytest.raises(ValidationFailedError) as refused:
        query.finish()
    assert _details(refused.value) == [
        ("limit", "DUPLICATE"), ("limit", "OUT_OF_RANGE"), ("offset", "INVALID_INTEGER"),
    ]  # fmt: skip
    unknown = QueryParameters([("surprise", "1"), ("limit", "0")], ("limit",))
    unknown.window()
    with pytest.raises(ValidationFailedError) as alone:
        unknown.finish()
    assert _details(alone.value) == [("query", "UNKNOWN_PARAMETER")]


@pytest.mark.parametrize(
    ("value", "issue"),
    [("true", None), ("false", None), ("True", "INVALID_VALUE"), ("1", "INVALID_VALUE")],
)
def test_a_boolean_parameter_is_true_or_false_as_spelled(value: str, issue: str | None) -> None:
    query = QueryParameters([("verified", value)], ("verified",))
    query.boolean("verified")
    if issue is None:
        query.finish()
        return
    with pytest.raises(ValidationFailedError) as refused:
        query.finish()
    assert _details(refused.value) == [("verified", issue)]


@pytest.mark.parametrize(
    ("value", "issue"), [("TAPE_UPLOADED", None), ("tape", "PATTERN_MISMATCH"), ("A" * 65, "TOO_LONG")]
)
def test_a_code_parameter_is_upper_snake_case(value: str, issue: str | None) -> None:
    query = QueryParameters([("action", value)], ("action",))
    assert (query.code("action") is None) == (issue is not None)


@pytest.mark.parametrize(
    "text",
    [
        "8F14E45F-CEEA-467F-A8F2-5F6F8B6F1B2A",
        "{8f14e45f-ceea-467f-a8f2-5f6f8b6f1b2a}",
        "8f14e45fceea467fa8f25f6f8b6f1b2a",
    ],
)
def test_a_path_id_is_accepted_only_in_its_canonical_form(text: str) -> None:
    with pytest.raises(ValidationFailedError) as refused:
        path_id(text, "loan_id")
    assert _details(refused.value) == [("loan_id", "PATTERN_MISMATCH")]
    assert str(path_id(UUID_TEXT, "loan_id")) == UUID_TEXT


UUID_TEXT = "8f14e45f-ceea-467f-a8f2-5f6f8b6f1b2a"
LONG = "long-enough-1"
MODEL_CASES: list[tuple[type[models.RequestBody], dict[str, object], list[tuple[str, str]]]] = [
    (models.LoginBody, {"email": "not-an-email", "password": "x"}, [("email", "PATTERN_MISMATCH")]),
    (models.LoginBody, {"email": "a@b.example"}, [("password", "REQUIRED")]),
    (models.LoginBody, {"email": "a@b.example", "password": ""}, [("password", "TOO_SHORT")]),
    (models.UserCreateBody, {"email": "a@b.example", "display_name": "A", "role": "ROOT", "password": LONG},
     [("role", "INVALID_VALUE")]),
    (models.UserCreateBody, {"email": "a@b.example", "display_name": "A", "role": "ADMIN", "password": 12},
     [("password", "INVALID_TYPE")]),
    (models.ReleaseBody, {"facility_id": "x", "loan_ids": [], "as_of_date": "2026-02-30"},
     [("facility_id", "PATTERN_MISMATCH"), ("loan_ids", "TOO_FEW_ITEMS"), ("as_of_date", "INVALID_DATE")]),
    (models.ReleaseBody, {"facility_id": UUID_TEXT, "loan_ids": [UUID_TEXT] * 2, "as_of_date": "2026-02-03"},
     [("loan_ids", "DUPLICATE")]),
    (models.AlertReviewBody, {"action": "START_REVIEW", "note": "n" * 501}, [("note", "TOO_LONG")]),
    (models.LoanSearchBody, {"vin": "1HGCM82633A00435O"}, [("vin", "PATTERN_MISMATCH")]),
    (models.UserUpdateBody, {"active": "yes"}, [("active", "INVALID_TYPE")]),
    (models.LoginBody, {"email": "a@b.example", "password": "x", "extra": 1}, [("body", "UNKNOWN_FIELD")]),
]  # fmt: skip


@pytest.mark.parametrize(("model", "document", "expected"), MODEL_CASES)
def test_request_models_report_fields_and_issue_codes_only(
    model: type[models.RequestBody], document: dict[str, object], expected: list[tuple[str, str]]
) -> None:
    with pytest.raises(ValidationError) as refused:
        model.model_validate(document)
    assert [(d.field, d.issue) for d in validation_details(refused.value)] == expected


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (NotFoundError(), 404, "NOT_FOUND"),
        (ValidationFailedError((ErrorDetail("x", "REQUIRED"),)), 422, "VALIDATION_ERROR"),
        (BodyTooLargeError(), 413, "VALIDATION_ERROR"),
        (RegistryUnavailableError(), 503, "DEPENDENCY_UNAVAILABLE"),
        (StoreUnavailableError(), 503, "DEPENDENCY_UNAVAILABLE"),
        (RegistryRejectedError(400), 502, "DEPENDENCY_REJECTED"),
        (RegistryIntegrityBrokenError(), 409, "REGISTRY_INTEGRITY_BROKEN"),
        (AlertTransitionInvalidError("alert", "CLEARED", "REVIEWING"), 409, "ALERT_TRANSITION_INVALID"),
        (PositionAlreadyRecordedError(), 409, "POSITION_ALREADY_RECORDED"),
        (DomainError(), 500, "INTERNAL_ERROR"),
    ],
)
def test_business_errors_map_to_the_status_and_code_of_spec_18_3(
    error: DomainError, status: int, code: str
) -> None:
    failure = failure_of(error)
    assert (failure.status, failure.code) == (status, code)
    assert MESSAGES[failure.code].endswith(".")


def test_the_answers_with_a_header_carry_it() -> None:
    assert failure_of(LoginRateLimitedError(42)).headers == {"Retry-After": "42"}
    assert failure_of(MethodNotAllowedError("GET, POST")).headers == {"Allow": "GET, POST"}
    assert failure_of(UnauthenticatedError()).headers == {"WWW-Authenticate": "Bearer"}
    assert set(STATUS) == set(MESSAGES) - {code for code in MESSAGES if code not in STATUS}


def _form(*parts: tuple[str, str | None, bytes], close: bool = True) -> bytes:
    body = b""
    for name, file_name, data in parts:
        disposition = f'form-data; name="{name}"' + (
            f'; filename="{file_name}"' if file_name is not None else ""
        )
        body += f"--{BOUNDARY}\r\nContent-Disposition: {disposition}\r\n\r\n".encode() + data + b"\r\n"
    return body + (f"--{BOUNDARY}--\r\n".encode() if close else b"")


def _read(body: bytes, chunk: int = 7, content_type: str | None = None, length: bool = True) -> UploadForm:
    headers = [(b"content-type", (content_type or f"multipart/form-data; boundary={BOUNDARY}").encode())]
    if length:
        headers.append((b"content-length", str(len(body)).encode()))
    chunks: list[MutableMapping[str, Any]] = [
        {"type": "http.request", "body": body[i : i + chunk], "more_body": i + chunk < len(body)}
        for i in range(0, max(len(body), 1), chunk)
    ]

    async def receive() -> MutableMapping[str, Any]:
        return chunks.pop(0)

    request = Request({"type": "http", "method": "POST", "headers": headers, "path": "/v1/tapes"}, receive)
    return asyncio.run(read_upload(request))


FIELDS = (("facility_id", None, b"f"), ("kind", None, b"BACK_BOOK"), ("as_of_date", None, b"2026-09-30"))


def test_the_upload_reader_reads_a_form_in_any_chunking() -> None:
    body = _form(*FIELDS, ("file", "../tape.csv", b"a,b\r\n1,2\r\n"))
    for chunk in (1, 3, 64, 100_000):
        form = _read(body, chunk)
        assert form.fields == {"facility_id": "f", "kind": "BACK_BOOK", "as_of_date": "2026-09-30"}
        assert (form.file_name, bytes(form.data or b"")) == ("../tape.csv", b"a,b\r\n1,2\r\n")


def test_an_oversized_file_part_is_refused_with_the_hash_of_all_of_it() -> None:
    content = b"x" * (MAX_TAPE_BYTES + 10)
    with pytest.raises(UploadTooLargeError) as refused:
        _read(_form(*FIELDS, ("file", "t.csv", content)), 65536, length=False)
    assert refused.value.form.file_sha256() == hashlib.sha256(content).hexdigest()
    assert refused.value.form.fields["kind"] == "BACK_BOOK"
    with pytest.raises(UploadTooLargeError):
        _read(_form(*FIELDS, ("file", "t.csv", content)), 65536)  # refused on Content-Length


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        (_form(*FIELDS), ("file", "REQUIRED")),
        (_form(*FIELDS, ("file", "t", b"x"), ("kind", None, b"PLEDGE")), ("kind", "DUPLICATE")),
        (_form(*FIELDS, ("other", None, b"x")), ("body", "UNKNOWN_FIELD")),
        (_form(*FIELDS, ("file", "t", b"x"), close=False), ("body", "INVALID_VALUE")),
        (_form(("kind", None, b"K" * 300), ("file", "t", b"x")), ("kind", "TOO_LONG")),
        (_form(("kind", None, b"\xff"), ("file", "t", b"x")), ("kind", "INVALID_VALUE")),
    ],
)
def test_a_form_that_is_not_the_four_fields_is_refused_by_field_and_issue(
    body: bytes, detail: tuple[str, str]
) -> None:
    with pytest.raises(ValidationFailedError) as refused:
        _read(body)
    assert _details(refused.value)[0] == detail


@pytest.mark.parametrize(
    ("content_type", "detail"),
    [
        ("application/json", ("Content-Type", "INVALID_VALUE")),
        ("multipart/form-data", ("Content-Type", "INVALID_VALUE")),
    ],
)
def test_the_upload_content_type_must_be_a_form_with_a_boundary(
    content_type: str, detail: tuple[str, str]
) -> None:
    with pytest.raises(ValidationFailedError) as refused:
        _read(_form(*FIELDS, ("file", "t", b"x")), content_type=content_type)
    assert _details(refused.value) == [detail]
