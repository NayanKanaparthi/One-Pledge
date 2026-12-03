"""Wire rules of `SubmissionRequest`, of query strings and of the error envelope (`registry.yaml`).

A problem is a field name and an issue code. No message, detail or log line ever repeats a
submitted value. The request model, the issue codes and the order of the checks are the layer 1
double's (decision 11; `contracts/fakes/.../registry/wire.py`, `web/requests.py`, `json_body.py`):

1. The body is one JSON object: valid UTF-8, nesting at most 32 levels, no number literal over 30
   characters, no repeated key, no NaN or Infinity; otherwise `body` INVALID_JSON. A body sent
   without `Content-Type: application/json` is `Content-Type` INVALID_VALUE.
2. An unknown query parameter (`query` UNKNOWN_PARAMETER) or unknown body field (`body`
   UNKNOWN_FIELD) is reported first and alone.
3. Then every field problem together, with the `Idempotency-Key` problem last.

A route without a body reads its query string the same way (the double's `validation.py`): an
undeclared parameter is `query` UNKNOWN_PARAMETER, alone; then a repeated parameter is DUPLICATE,
and an integer that is not `^-?[0-9]{1,18}$` is INVALID_INTEGER or, outside its bounds,
OUT_OF_RANGE, and a value outside an enumeration is INVALID_VALUE, in the order the route reads
its parameters. `CasePositionRequest` follows the order of a body route: unknown names alone, then
every field problem.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from pydantic_core import PydanticCustomError

from onepledge_registry.domain.canonical_json import JsonValue
from onepledge_registry.domain.errors import ErrorDetail
from onepledge_registry.domain.submission import Submission, SubmissionItem
from onepledge_registry.domain.tokens import FIELD_KINDS, CaseStatus, Position, SubmissionKind

MAX_BODY_BYTES = 1_048_576
JSON_MEDIA_TYPE = "application/json"
MAX_DEPTH = 32
MAX_NUMBER_LENGTH = 30
MAX_ITEMS = 500
MAX_TEXT = 255
MAX_INT = 2_147_483_647
SCHEMA_VERSION = 1
CODE_PATTERN = r"^[0-9a-f]{64}$"
KEY_VERSION_PATTERN = r"^[1-9][0-9]*\.[1-9][0-9]*$"
CANONICAL_UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
_IDEMPOTENCY_KEY = re.compile(r"[0-9a-f]{64}")
_CANONICAL_UUID = re.compile(CANONICAL_UUID_PATTERN)
_NUMBER_CHARACTERS = frozenset("0123456789+-.eE")
OUTBOX_LIMIT = "limit"
OUTBOX_LIMIT_DEFAULT = 100
OUTBOX_LIMIT_MAX = 200
MAX_DIGITS = 18
_DIGITS = "0123456789"
# `Limit` and `Offset` of `registry.yaml` components; the offset bound is the double's MAX_OFFSET.
CASES_LIMIT_DEFAULT = 50
CASES_LIMIT_MAX = 200
MAX_OFFSET = 1_000_000
# `GET /v1/ledger/events`: `after_seq` up to the 18 digit bound (the double's MAX_SEQ), `limit` 1 to 1000.
MAX_SEQ = 10**MAX_DIGITS - 1
LEDGER_LIMIT_DEFAULT = 500
LEDGER_LIMIT_MAX = 1000
LEDGER_VIEWS = ("headers", "full")

# The fixed sentence of each code (the double's `MESSAGES`). None is built from request data.
MESSAGES: Mapping[str, str] = MappingProxyType(
    {
        "UNAUTHENTICATED": "A valid API key is required.",
        "FORBIDDEN": "This key is not allowed to perform this action.",
        "VALIDATION_ERROR": "The request is not valid. See details.",
        "NOT_FOUND": "The requested resource does not exist.",
        "METHOD_NOT_ALLOWED": "This method is not allowed on this resource.",
        "IDEMPOTENCY_KEY_REUSED": "This idempotency key was already used with a different request body.",
        "KEY_VERSION_MISMATCH": "The key version of this submission is not the current key version.",
        "SUBMISSION_NOT_FOUND": "No submission with this id exists for the caller.",
        "CERTIFICATE_NOT_FOUND": "No certificate with this id exists for the caller.",
        "CASE_NOT_FOUND": "No case with this id exists for the caller.",
        "CASE_ALREADY_RESOLVED": "This case is already resolved.",
        "POSITION_ALREADY_RECORDED": "A different position was already recorded for this case.",
        "OUTBOX_MESSAGE_NOT_FOUND": "No outbox message with this id exists for the caller.",
        "NO_CHECKPOINT": "No checkpoint has been signed yet.",
        "PAYLOAD_TOO_LARGE": "The request body is too large.",
        "RATE_LIMITED": "The daily limit for this caller is used up. Retry after the time in Retry-After.",
        "SERVICE_UNAVAILABLE": "The service is temporarily unavailable. Try again.",
        "INTERNAL_ERROR": "An unexpected error occurred. Quote the request id when reporting it.",
    }
)


class ApiError(Exception):
    """An answer in the contract's error envelope: a status, a code, and optional details."""

    def __init__(
        self,
        status: int,
        code: str,
        details: Sequence[ErrorDetail] = (),
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.details = tuple(details)
        self.retry_after_seconds = retry_after_seconds


def validation_error(*details: ErrorDetail) -> ApiError:
    """422 VALIDATION_ERROR with these details."""
    return ApiError(422, "VALIDATION_ERROR", details)


def is_canonical_uuid(text: str) -> bool:
    """36 lower case hexadecimal characters with hyphens in the 8-4-4-4-12 positions."""
    return _CANONICAL_UUID.fullmatch(text) is not None


type Token = Annotated[str, Field(pattern=CODE_PATTERN)]


class FieldTokensModel(BaseModel):
    """`FieldTokens`: the seven field tokens of a loan."""

    model_config = ConfigDict(extra="forbid", strict=True)

    VIN: Token
    BORROWER: Token
    AMOUNT_EXACT: Token
    AMOUNT_100: Token
    AMOUNT_1000: Token
    DATE_DAY: Token
    DATE_MONTH: Token


class SubmissionItemModel(BaseModel):
    """`SubmissionItem`."""

    model_config = ConfigDict(extra="forbid", strict=True)

    item_ref: Annotated[str, Field(pattern=CANONICAL_UUID_PATTERN)]
    asset_token: Token
    field_tokens: FieldTokensModel | None = None


class SubmissionRequestModel(BaseModel):
    """`SubmissionRequest`."""

    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: int
    kind: Literal["BACK_BOOK", "PLEDGE", "RELEASE"]
    key_version: Annotated[str, Field(pattern=KEY_VERSION_PATTERN, max_length=MAX_TEXT)]
    items: Annotated[list[SubmissionItemModel], Field(min_length=1, max_length=MAX_ITEMS)]

    @field_validator("key_version")
    @classmethod
    def _key_version_parts_fit_an_int_column(cls, value: str) -> str:
        """Each of the two key versions fits an `int` column (the double's bound)."""
        if any(len(part) > len(str(MAX_INT)) or int(part) > MAX_INT for part in value.split(".")):
            raise PydanticCustomError("less_than_equal", "a key version is out of range")
        return value

    @field_validator("schema_version")
    @classmethod
    def _schema_version_is_one(cls, value: int) -> int:
        """`const: 1`. The strict model already refused 1.0, true and "1"."""
        if value != SCHEMA_VERSION:
            raise ValueError("schema_version")
        return value

    def to_submission(self) -> Submission:
        """The domain value of the request."""
        items = tuple(
            SubmissionItem(
                item_ref=item.item_ref,
                asset_token=item.asset_token,
                field_tokens=(
                    {kind: str(getattr(item.field_tokens, kind)) for kind in FIELD_KINDS}
                    if item.field_tokens is not None
                    else None
                ),
            )
            for item in self.items
        )
        return Submission(kind=SubmissionKind(self.kind), key_version=self.key_version, items=items)


# pydantic error types mapped to the double's issue vocabulary (`web/requests.py`).
_ISSUES: Mapping[str, str] = MappingProxyType(
    {
        "missing": "REQUIRED",
        "extra_forbidden": "UNKNOWN_FIELD",
        "string_pattern_mismatch": "PATTERN_MISMATCH",
        "string_too_short": "TOO_SHORT",
        "string_too_long": "TOO_LONG",
        "too_short": "TOO_FEW_ITEMS",
        "too_long": "TOO_MANY_ITEMS",
        "uuid_parsing": "PATTERN_MISMATCH",
        "greater_than_equal": "OUT_OF_RANGE",
        "less_than_equal": "OUT_OF_RANGE",
        "greater_than": "OUT_OF_RANGE",
        "less_than": "OUT_OF_RANGE",
        "literal_error": "INVALID_VALUE",
        "enum": "INVALID_VALUE",
        "value_error": "INVALID_VALUE",
        "json_invalid": "INVALID_JSON",
        "int_from_float": "INVALID_TYPE",
    }
)
_ENUM_ERRORS = frozenset({"literal_error", "enum"})
_LOCATION_ROOTS = frozenset({"body", "query", "path", "header"})


def _field_name(location: Sequence[int | str]) -> str:
    parts: list[str] = []
    for part in location:
        if isinstance(part, int):
            parts.append(f"[{part}]")
        elif part not in _LOCATION_ROOTS:
            parts.append(("." if parts else "") + part)
    return "".join(parts) or "body"


def _issue(error: Mapping[str, Any]) -> str:
    kind = str(error.get("type", ""))
    if kind in _ENUM_ERRORS and not isinstance(error.get("input"), str):
        return "INVALID_TYPE"
    if kind in _ISSUES:
        return _ISSUES[kind]
    if kind.endswith("_type") or kind.endswith("_parsing"):
        return "INVALID_TYPE"
    return "INVALID_VALUE"


def details_from_pydantic(errors: Sequence[Mapping[str, Any]]) -> tuple[ErrorDetail, ...]:
    """Field and issue per pydantic error, with no input. Every unknown key is one `body` UNKNOWN_FIELD."""
    details: list[ErrorDetail] = []
    for error in errors:
        issue = _issue(error)
        field = "body" if issue == "UNKNOWN_FIELD" else _field_name(tuple(error.get("loc", ())))
        detail = ErrorDetail(field, issue)
        if detail not in details:
            details.append(detail)
    return tuple(details)


def _string_end(text: str, index: int) -> int:
    end = len(text)
    while index < end:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        index += 1
        if char == '"':
            break
    return index


def _within_bounds(text: str) -> bool:
    """Depth and number length on the raw text, strings skipped, before any value is built."""
    depth = number_length = 0
    index, end = 0, len(text)
    while index < end:
        char = text[index]
        if char == '"':
            index = _string_end(text, index + 1)
            number_length = 0
            continue
        number_length = number_length + 1 if char in _NUMBER_CHARACTERS else 0
        depth += (char in "[{") - (char in "]}")
        if number_length > MAX_NUMBER_LENGTH or depth > MAX_DEPTH:
            return False
        index += 1
    return True


class _RefusedJsonError(ValueError):
    """An object repeats a key, or the text uses NaN or Infinity."""


def _object_without_repeats(pairs: list[tuple[str, object]]) -> dict[str, object]:
    document: dict[str, object] = {}
    for key, value in pairs:
        if key in document:
            raise _RefusedJsonError
        document[key] = value
    return document


def _refuse_constant(name: str) -> object:
    raise _RefusedJsonError(name)


def parse_json_object(body: bytes, content_type: str | None) -> dict[str, JsonValue]:
    """The body as one bounded JSON object: the Content-Type first, then the parse."""
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if media_type != JSON_MEDIA_TYPE:
        raise validation_error(ErrorDetail("Content-Type", "INVALID_VALUE"))
    invalid = validation_error(ErrorDetail("body", "INVALID_JSON"))
    try:
        text = body.decode("utf-8")
        if not _within_bounds(text):
            raise invalid
        document = json.loads(
            text, object_pairs_hook=_object_without_repeats, parse_constant=_refuse_constant
        )
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise invalid from None
    if not isinstance(document, dict):
        raise invalid
    parsed: dict[str, JsonValue] = document
    return parsed


def idempotency_key_details(values: Sequence[str]) -> tuple[ErrorDetail, ...]:
    """A repeated key is DUPLICATE, a missing one REQUIRED, a malformed one PATTERN_MISMATCH."""
    if len(values) > 1:
        return (ErrorDetail("Idempotency-Key", "DUPLICATE"),)
    if not values:
        return (ErrorDetail("Idempotency-Key", "REQUIRED"),)
    if not _IDEMPOTENCY_KEY.fullmatch(values[0]):
        return (ErrorDetail("Idempotency-Key", "PATTERN_MISMATCH"),)
    return ()


@dataclass(frozen=True)
class SubmissionCall:
    """A submission past every wire check."""

    idempotency_key: str
    submission: Submission


def parse_submission(body: bytes, has_query: bool, idempotency_keys: Sequence[str]) -> SubmissionCall:
    """Unknown names first and alone, then every field and header problem together (the double's order)."""
    body_details: list[ErrorDetail] = []
    model: SubmissionRequestModel | None = None
    try:
        model = SubmissionRequestModel.model_validate_json(body)
    except ValidationError as error:
        body_details = list(details_from_pydantic(error.errors()))
    unknown = [ErrorDetail("query", "UNKNOWN_PARAMETER")] if has_query else []
    unknown += [detail for detail in body_details if detail.issue == "UNKNOWN_FIELD"]
    if unknown:
        raise validation_error(*unknown)
    details = [*body_details, *idempotency_key_details(idempotency_keys)]
    if details or model is None:
        raise validation_error(*details)
    return SubmissionCall(idempotency_keys[0], model.to_submission())


def parse_integer_text(text: str, minimum: int, maximum: int) -> int | str:
    """A query value's integer, or its issue: INVALID_INTEGER unless `^-?[0-9]{1,18}$`, else OUT_OF_RANGE.

    The value is built digit by digit from `0` to `9`, so no other digit character can count.
    """
    negative = text.startswith("-")
    digits = text[1:] if negative else text
    if not 1 <= len(digits) <= MAX_DIGITS or any(char not in _DIGITS for char in digits):
        return "INVALID_INTEGER"
    number = 0
    for char in digits:
        number = number * 10 + _DIGITS.index(char)
    number = -number if negative else number
    if not minimum <= number <= maximum:
        return "OUT_OF_RANGE"
    return number


class QueryParameters:
    """The query string of one request, checked against the parameters its route declares (the double's)."""

    def __init__(self, items: Sequence[tuple[str, str]], declared: Sequence[str]) -> None:
        self._values: dict[str, str] = {}
        self._details: list[ErrorDetail] = []
        self._unknown = False
        for name, value in items:
            if name not in declared:
                self._unknown = True
            elif name in self._values:
                self._add(ErrorDetail(name, "DUPLICATE"))
            else:
                self._values[name] = value

    def _add(self, detail: ErrorDetail) -> None:
        if detail not in self._details:
            self._details.append(detail)

    def integer(self, name: str, default: int, minimum: int, maximum: int) -> int:
        """A bounded integer parameter, the default when absent (or when refused)."""
        text = self._values.get(name)
        if text is None:
            return default
        parsed = parse_integer_text(text, minimum, maximum)
        if isinstance(parsed, str):
            self._add(ErrorDetail(name, parsed))
            return default
        return parsed

    def choice(self, name: str, values: Sequence[str]) -> str | None:
        """One value of an enumeration, or None when absent (or when refused)."""
        text = self._values.get(name)
        if text is not None and text not in values:
            self._add(ErrorDetail(name, "INVALID_VALUE"))
            return None
        return text

    def unknown_details(self) -> list[ErrorDetail]:
        """The one `query` UNKNOWN_PARAMETER detail when an undeclared parameter was sent."""
        return [ErrorDetail("query", "UNKNOWN_PARAMETER")] if self._unknown else []

    def field_details(self) -> list[ErrorDetail]:
        """The problems of the declared parameters, in the order they were found."""
        return list(self._details)

    def finish(self) -> None:
        """422 with an unknown parameter alone, else with every parameter problem; nothing when clean."""
        details = self.unknown_details() or self.field_details()
        if details:
            raise validation_error(*details)


def refuse_query(items: Sequence[tuple[str, str]]) -> None:
    """A route that declares no parameter: any parameter is `query` UNKNOWN_PARAMETER."""
    QueryParameters(items, ()).finish()


def outbox_limit(items: Sequence[tuple[str, str]]) -> int:
    """`limit` of `GET /v1/outbox`: 1 to 200, default 100, checked in the double's order."""
    query = QueryParameters(items, (OUTBOX_LIMIT,))
    limit = query.integer(OUTBOX_LIMIT, OUTBOX_LIMIT_DEFAULT, 1, OUTBOX_LIMIT_MAX)
    query.finish()
    return limit


@dataclass(frozen=True)
class CaseQuery:
    """The checked query of `GET /v1/cases`."""

    status: CaseStatus | None
    limit: int
    offset: int


def case_query(items: Sequence[tuple[str, str]]) -> CaseQuery:
    """`status` (a `CaseStatus`), `limit` (1 to 200, default 50), `offset` (0 to 1,000,000, default 0)."""
    query = QueryParameters(items, ("status", "limit", "offset"))
    status = query.choice("status", [member.value for member in CaseStatus])
    limit = query.integer("limit", CASES_LIMIT_DEFAULT, 1, CASES_LIMIT_MAX)
    offset = query.integer("offset", 0, 0, MAX_OFFSET)
    query.finish()
    return CaseQuery(None if status is None else CaseStatus(status), limit, offset)


@dataclass(frozen=True)
class LedgerQuery:
    """The checked query of `GET /v1/ledger/events`."""

    after_seq: int
    limit: int
    full: bool


def ledger_query(items: Sequence[tuple[str, str]]) -> LedgerQuery:
    """`after_seq` (0 up, default 0), `limit` (1 to 1000, default 500), `view` (`headers` or `full`)."""
    query = QueryParameters(items, ("after_seq", "limit", "view"))
    after_seq = query.integer("after_seq", 0, 0, MAX_SEQ)
    limit = query.integer("limit", LEDGER_LIMIT_DEFAULT, 1, LEDGER_LIMIT_MAX)
    view = query.choice("view", LEDGER_VIEWS) or "headers"
    query.finish()
    return LedgerQuery(after_seq, limit, view == "full")


class CasePositionRequestModel(BaseModel):
    """`CasePositionRequest`."""

    model_config = ConfigDict(extra="forbid", strict=True)

    position: Literal["DATA_ERROR", "CONFIRMED_DOUBLE_PLEDGE"]


def parse_position(body: bytes, query_items: Sequence[tuple[str, str]]) -> Position:
    """A body already past its Content-Type and JSON checks: unknown names alone, then every problem."""
    query = QueryParameters(query_items, ())
    body_details: list[ErrorDetail] = []
    model: CasePositionRequestModel | None = None
    try:
        model = CasePositionRequestModel.model_validate_json(body)
    except ValidationError as error:
        body_details = list(details_from_pydantic(error.errors()))
    unknown = [*query.unknown_details(), *(d for d in body_details if d.issue == "UNKNOWN_FIELD")]
    if unknown:
        raise validation_error(*unknown)
    details = [*query.field_details(), *body_details]
    if details or model is None:
        raise validation_error(*details)
    return Position(model.position)
