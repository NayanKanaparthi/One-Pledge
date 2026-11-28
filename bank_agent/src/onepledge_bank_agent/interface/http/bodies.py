"""Reading a JSON request body in the order of SPEC_DECISIONS 66 (steps 4 to 8).

(4) size: a `Content-Length` above 64 KiB, or more bytes than that while reading, is 413 before
anything is parsed (SPEC 16.6); (5) `Content-Type` must be `application/json` (SPEC_DECISIONS 38),
and a repeated `Content-Type` or `Content-Length` is DUPLICATE (112.8); (6) one bounded JSON object,
else `body` INVALID_JSON; (7) an unknown key is `body` UNKNOWN_FIELD, never named; (8) every field
against its model. Details name fields and issue codes only: pydantic's `input`, `ctx` and `url`
never leave this module, so no submitted value is echoed.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from fastapi import Request
from pydantic import ValidationError

from onepledge_bank_agent.domain.errors import ErrorDetail, ValidationFailedError
from onepledge_bank_agent.domain.text_rules import parse_integer
from onepledge_bank_agent.infrastructure.bounded_json import JsonRefusedError, loads
from onepledge_bank_agent.interface.http.errors import BodyTooLargeError
from onepledge_bank_agent.interface.http.models import BodyIssueError, RequestBody
from onepledge_bank_agent.interface.http.query import QueryParameters

MAX_JSON_BYTES = 64 * 1024
SINGLE_HEADERS = ("Content-Type", "Content-Length", "Idempotency-Key")
ISSUES: Mapping[str, str] = MappingProxyType(
    {
        "missing": "REQUIRED",
        "string_too_short": "TOO_SHORT",
        "string_too_long": "TOO_LONG",
        "string_pattern_mismatch": "PATTERN_MISMATCH",
        "literal_error": "INVALID_VALUE",
        "enum": "INVALID_VALUE",
        "too_short": "TOO_FEW_ITEMS",
        "too_long": "TOO_MANY_ITEMS",
    }
)
"""pydantic error types to the issue vocabulary of SPEC_DECISIONS 22.7; any `*_type` is INVALID_TYPE."""
VOCABULARY = frozenset(
    {"REQUIRED", "INVALID_TYPE", "OUT_OF_RANGE", "PATTERN_MISMATCH", "INVALID_VALUE", "INVALID_DATE",
     "TOO_LONG", "TOO_SHORT", "TOO_MANY_ITEMS", "TOO_FEW_ITEMS", "DUPLICATE"}
)  # fmt: skip


def refuse_repeated_headers(request: Request) -> None:
    """A repeated `Content-Type`, `Content-Length` or `Idempotency-Key` is 422 DUPLICATE (SPEC_DECISIONS
    112.8); a repeated credential is refused earlier, by authentication."""
    repeated = [
        ErrorDetail(name, "DUPLICATE") for name in SINGLE_HEADERS if len(request.headers.getlist(name)) > 1
    ]
    if repeated:
        raise ValidationFailedError(tuple(repeated))


def declared_length(request: Request) -> int | None:
    """The `Content-Length` the client declared, if it declared one."""
    text = request.headers.get("Content-Length")
    if text is None:
        return None
    try:
        return parse_integer(text, "Content-Length", 0)
    except ValueError:
        raise ValidationFailedError((ErrorDetail("Content-Length", "INVALID_INTEGER"),)) from None


async def read_limited(request: Request, limit: int) -> bytes:
    """The body, refused with 413 as soon as it is longer than `limit` (never buffering more than one
    chunk beyond it)."""
    declared = declared_length(request)
    if declared is not None and declared > limit:
        raise BodyTooLargeError
    received = bytearray()
    async for chunk in request.stream():
        received += chunk
        if len(received) > limit:
            raise BodyTooLargeError
    return bytes(received)


def _field(location: tuple[int | str, ...]) -> str:
    """`loan_ids[3]` from pydantic's location, which names only schema fields and indexes."""
    name = ""
    for part in location:
        name += f"[{part}]" if isinstance(part, int) else (f".{part}" if name else str(part))
    return name or "body"


def _issue(error: Mapping[str, object]) -> str:
    kind = str(error.get("type", ""))
    context = error.get("ctx")
    cause = context.get("error") if isinstance(context, dict) else None
    if isinstance(cause, BodyIssueError) and str(cause) in VOCABULARY:
        return str(cause)
    if kind.endswith("_type") or kind in ("is_instance_of", "none_required"):
        return "INVALID_TYPE"
    return ISSUES.get(kind, "INVALID_VALUE")


def validation_details(error: ValidationError) -> tuple[ErrorDetail, ...]:
    """One detail per field problem; an unknown key is the single `body` UNKNOWN_FIELD (step 7)."""
    errors = error.errors(include_url=False, include_input=False)
    if any(item["type"] == "extra_forbidden" for item in errors):
        return (ErrorDetail("body", "UNKNOWN_FIELD"),)
    details: list[ErrorDetail] = []
    for item in errors:
        detail = ErrorDetail(_field(tuple(item["loc"])), _issue(item))
        if detail not in details:
            details.append(detail)
    return tuple(details)


async def json_body[M: RequestBody](request: Request, model: type[M], query: QueryParameters) -> M:
    """The validated body of a JSON request; the query string's unknown parameters are refused with the
    body's unknown keys (step 7), before any field is validated."""
    refuse_repeated_headers(request)
    raw = await read_limited(request, MAX_JSON_BYTES)
    content_type = request.headers.get("Content-Type")
    if content_type is None:
        raise ValidationFailedError((ErrorDetail("Content-Type", "REQUIRED"),))
    if content_type.split(";", 1)[0].strip(" \t").lower() != "application/json":
        raise ValidationFailedError((ErrorDetail("Content-Type", "INVALID_VALUE"),))
    try:
        document = loads(raw)
    except JsonRefusedError:
        raise ValidationFailedError((ErrorDetail("body", "INVALID_JSON"),)) from None
    if not isinstance(document, dict):
        raise ValidationFailedError((ErrorDetail("body", "INVALID_JSON"),))
    if any(key not in model.model_fields for key in document):
        raise ValidationFailedError((ErrorDetail("body", "UNKNOWN_FIELD"),))
    query.finish()
    nulls = [ErrorDetail(key, "INVALID_TYPE") for key, value in document.items() if value is None]
    if nulls:  # no field of any request schema may be null (SPEC_DECISIONS 38)
        raise ValidationFailedError(tuple(nulls))
    if len(document) < model.MIN_FIELDS:
        raise ValidationFailedError((ErrorDetail("body", "REQUIRED"),))
    try:
        return model.model_validate(document)
    except ValidationError as error:
        raise ValidationFailedError(validation_details(error)) from None
