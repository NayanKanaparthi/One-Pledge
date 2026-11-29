"""The error envelope of `bank_agent.yaml` and the one table of HTTP statuses (SPEC 4, 18.3).

Every error a caller sees is an `ErrorResponse`: a code of the contract, its fixed sentence from
`domain/errors.MESSAGES` (never built from request data), the request id and, for validation
errors, details that name a field and an issue code only. A business error raised below the
interface is mapped here: a dependency that is not reachable is `DEPENDENCY_UNAVAILABLE` (503),
one that refused is `DEPENDENCY_REJECTED` (502, SPEC_DECISIONS 59), the halt rule is 409
`REGISTRY_INTEGRITY_BROKEN` (SPEC_DECISIONS 56), and a code the contract does not know is 500
`INTERNAL_ERROR`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from fastapi.responses import JSONResponse

from onepledge_bank_agent.domain.dependency_errors import RegistryIntegrityBrokenError
from onepledge_bank_agent.domain.errors import (
    MESSAGES,
    DomainError,
    ErrorDetail,
    InvalidValueError,
    LoginRateLimitedError,
    PipelineStageError,
)
from onepledge_bank_agent.domain.store_errors import StoreUnavailableError

STATUS: Mapping[str, int] = MappingProxyType(
    {
        "INVALID_CREDENTIALS": 401,
        "LOGIN_RATE_LIMITED": 429,
        "UNAUTHENTICATED": 401,
        "FORBIDDEN": 403,
        "VALIDATION_ERROR": 422,
        "NOT_FOUND": 404,
        "METHOD_NOT_ALLOWED": 405,
        "FACILITY_NOT_FOUND": 404,
        "TAPE_DUPLICATE": 409,
        "TAPE_TOO_LARGE": 413,
        "TAPE_NOT_UTF8": 422,
        "TAPE_EMPTY": 422,
        "TAPE_HEADER_INVALID": 422,
        "TAPE_MALFORMED": 422,
        "TAPE_NOT_RETRYABLE": 409,
        "LOAN_NOT_LOCKED": 409,
        "LOAN_NOT_RESUBMITTABLE": 409,
        "ALERT_TRANSITION_INVALID": 409,
        "POSITION_ALREADY_RECORDED": 409,
        "USER_EMAIL_TAKEN": 409,
        "LAST_ADMIN": 409,
        "REGISTRY_INTEGRITY_BROKEN": 409,
        "DEPENDENCY_REJECTED": 502,
        "DEPENDENCY_UNAVAILABLE": 503,
        "NOT_READY": 503,
        "INTERNAL_ERROR": 500,
    }
)
"""The status of every code of the contract's `ErrorResponse` (SPEC 18.3)."""
VALIDATION_ERROR, INTERNAL_ERROR = "VALIDATION_ERROR", "INTERNAL_ERROR"
REQUEST_ID_HEADER = "X-Request-ID"
SECURITY_HEADERS: Mapping[str, str] = MappingProxyType(
    {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
)
"""Headers of every response of the bank agent (SPEC 16.6)."""


@dataclass(frozen=True)
class ApiFailure:
    """What a caller is told: a code of the contract, its status, details and extra headers."""

    code: str
    status: int
    details: tuple[ErrorDetail, ...] = ()
    headers: Mapping[str, str] = MappingProxyType({})


class BodyTooLargeError(InvalidValueError):
    """A JSON body above 64 KiB (SPEC 16.6): `VALIDATION_ERROR` with status 413 (SPEC 18.3)."""

    def __init__(self) -> None:
        super().__init__("body", "TOO_LONG")


class MethodNotAllowedError(DomainError):
    """The route exists with other methods; `allow` lists them for the `Allow` header (RFC 9110)."""

    code = "METHOD_NOT_ALLOWED"

    def __init__(self, allow: str) -> None:
        super().__init__()
        self.allow = allow


def _dependency(error: DomainError) -> ApiFailure | None:
    """The halt rule, and a dependency that could not be reached or refused (SPEC_DECISIONS 56, 59)."""
    if isinstance(error, RegistryIntegrityBrokenError):
        return ApiFailure(error.code, STATUS[error.code])
    if isinstance(error, PipelineStageError | StoreUnavailableError):
        transient = isinstance(error, StoreUnavailableError) or error.transient
        code = "DEPENDENCY_UNAVAILABLE" if transient else "DEPENDENCY_REJECTED"
        return ApiFailure(code, STATUS[code])
    return None


def _with_headers(error: DomainError) -> ApiFailure | None:
    """The codes whose answer carries a header: `Retry-After`, `Allow`, `WWW-Authenticate`."""
    if isinstance(error, LoginRateLimitedError):
        return ApiFailure(error.code, STATUS[error.code], (), {"Retry-After": str(error.retry_after)})
    if isinstance(error, MethodNotAllowedError):
        return ApiFailure(error.code, STATUS[error.code], (), {"Allow": error.allow})
    if error.code == "UNAUTHENTICATED":
        return ApiFailure(error.code, STATUS[error.code], (), {"WWW-Authenticate": "Bearer"})
    return None


def failure_of(error: DomainError) -> ApiFailure:
    """The failure a caller sees for a business error."""
    if isinstance(error, InvalidValueError):
        status = 413 if isinstance(error, BodyTooLargeError) else STATUS[VALIDATION_ERROR]
        return ApiFailure(VALIDATION_ERROR, status, error.details)
    found = _dependency(error) or _with_headers(error)
    if found is not None:
        return found
    if error.code not in STATUS:
        return ApiFailure(INTERNAL_ERROR, STATUS[INTERNAL_ERROR])
    return ApiFailure(error.code, STATUS[error.code], error.details)


def envelope(failure: ApiFailure, request_id: str) -> JSONResponse:
    """The `ErrorResponse` document with the fixed message of its code."""
    body: dict[str, object] = {
        "code": failure.code,
        "message": MESSAGES[failure.code],
        "request_id": request_id,
    }
    if failure.details:
        body["details"] = [{"field": d.field, "issue": d.issue} for d in failure.details]
    headers = {REQUEST_ID_HEADER: request_id, **SECURITY_HEADERS, **failure.headers}
    return JSONResponse(status_code=failure.status, content={"error": body}, headers=headers)
