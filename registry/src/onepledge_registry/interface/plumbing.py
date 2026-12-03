"""HTTP plumbing of the registry: the request id, the error envelope, the access records.

`RequestContextMiddleware` is plain ASGI, as in the key holder. It gives every request an id (the
caller's `X-Request-ID` when it is a canonical UUID, otherwise a new one), puts that id on every
response, refuses a repeated `X-Request-ID` with 422 before routing, answers any exception the app
raises with the 500 envelope, and writes one log line per request holding the route template,
never the path or the query (decision 6). A request that matched a route also gets one
`access_log` row: the template, the status, the credential id a route bound with
`bind_credential`, and the time (SPEC_DECISIONS 28). A row that cannot be written leaves the
response as it was and writes one warning line.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable, Mapping, MutableMapping
from types import MappingProxyType
from typing import Any

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from structlog.typing import FilteringBoundLogger

from onepledge_registry.domain.errors import (
    CaseAlreadyResolvedError,
    CaseNotFoundError,
    CertificateNotFoundError,
    ErrorDetail,
    ForbiddenError,
    IdempotencyKeyReusedError,
    InvalidSubmissionError,
    KeyVersionMismatchError,
    NoCheckpointError,
    OutboxMessageNotFoundError,
    PositionAlreadyRecordedError,
    RateLimitedError,
    RequestError,
    ServiceUnavailableError,
    SubmissionNotFoundError,
    UnauthenticatedError,
)
from onepledge_registry.infrastructure.logging_setup import (
    ACCESS_NOT_RECORDED,
    HTTP_REQUEST,
    UNHANDLED_EXCEPTION,
)
from onepledge_registry.interface.wire import (
    MAX_BODY_BYTES,
    MESSAGES,
    ApiError,
    is_canonical_uuid,
    validation_error,
)

REQUEST_ID_HEADER = "X-Request-ID"
REQUEST_ID_KEY = "onepledge.request_id"
CREDENTIAL_KEY = "onepledge.credential_id"
UNMATCHED = "unmatched"
HTTP_SERVER_ERROR = 500
# A repeated credential is 401; any other repeated header is 422 DUPLICATE (the double's rule).
_CREDENTIAL_HEADERS = frozenset({"x-api-key", "authorization"})

type Scope = MutableMapping[str, Any]
type Message = MutableMapping[str, Any]
type Receive = Callable[[], Awaitable[Message]]
type Send = Callable[[Message], Awaitable[None]]
type AsgiApp = Callable[[Scope, Receive, Send], Awaitable[None]]
type AccessRecorder = Callable[[str, int, str | None], None]


def request_id_of(scope: Mapping[str, Any]) -> str:
    """The request id the middleware bound."""
    value = scope.get(REQUEST_ID_KEY)
    return value if isinstance(value, str) else str(uuid.uuid4())


def bind_credential(request: Request, credential_id: str) -> None:
    """Name the credential that authenticated this request, for its access record."""
    request.scope[CREDENTIAL_KEY] = credential_id


def _credential_of(scope: Mapping[str, Any]) -> str | None:
    value = scope.get(CREDENTIAL_KEY)
    return value if isinstance(value, str) else None


def envelope(error: ApiError, request_id: str, headers: Mapping[str, str] | None = None) -> JSONResponse:
    """`ErrorResponse`: `code`, the fixed `message`, `request_id`, and `details` when there are any."""
    body: dict[str, object] = {"code": error.code, "message": MESSAGES[error.code], "request_id": request_id}
    if error.details:
        body["details"] = [{"field": detail.field, "issue": detail.issue} for detail in error.details]
    out = dict(headers or {})
    if error.retry_after_seconds is not None:
        out["Retry-After"] = str(error.retry_after_seconds)
    return JSONResponse(status_code=error.status, content={"error": body}, headers=out)


# Each business error's contract status and code; the details and Retry-After come from the error.
_ANSWERS: Mapping[type[RequestError], tuple[int, str]] = MappingProxyType(
    {
        UnauthenticatedError: (401, "UNAUTHENTICATED"),
        ForbiddenError: (403, "FORBIDDEN"),
        InvalidSubmissionError: (422, "VALIDATION_ERROR"),
        IdempotencyKeyReusedError: (409, "IDEMPOTENCY_KEY_REUSED"),
        KeyVersionMismatchError: (409, "KEY_VERSION_MISMATCH"),
        RateLimitedError: (429, "RATE_LIMITED"),
        ServiceUnavailableError: (503, "SERVICE_UNAVAILABLE"),
        CertificateNotFoundError: (404, "CERTIFICATE_NOT_FOUND"),
        OutboxMessageNotFoundError: (404, "OUTBOX_MESSAGE_NOT_FOUND"),
        NoCheckpointError: (404, "NO_CHECKPOINT"),
        SubmissionNotFoundError: (404, "SUBMISSION_NOT_FOUND"),
        CaseNotFoundError: (404, "CASE_NOT_FOUND"),
        CaseAlreadyResolvedError: (409, "CASE_ALREADY_RESOLVED"),
        PositionAlreadyRecordedError: (409, "POSITION_ALREADY_RECORDED"),
    }
)


def api_error(error: RequestError) -> ApiError:
    """The contract status and code of a business error."""
    status, code = _ANSWERS.get(type(error), (HTTP_SERVER_ERROR, "INTERNAL_ERROR"))
    details = error.details if isinstance(error, InvalidSubmissionError) else ()
    retry_after = error.retry_after_seconds if isinstance(error, RateLimitedError) else None
    return ApiError(status, code, details, retry_after)


def header_values(request: Request, name: str) -> list[str]:
    """Every value of a header, in order."""
    return request.headers.getlist(name)


def single_header(request: Request, name: str) -> str | None:
    """The one value of a header. A repeated credential is 401, any other repeated header 422."""
    values = request.headers.getlist(name)
    if len(values) > 1:
        if name.lower() in _CREDENTIAL_HEADERS:
            raise UnauthenticatedError
        raise validation_error(ErrorDetail(name, "DUPLICATE"))
    return values[0] if values else None


async def read_limited_body(request: Request) -> bytes:
    """The whole body, or 413 PAYLOAD_TOO_LARGE once it declares or carries more than the limit."""
    declared = single_header(request, "Content-Length")
    if declared is not None and declared.isascii() and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise ApiError(413, "PAYLOAD_TOO_LARGE")
    chunks: list[bytes] = []
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > MAX_BODY_BYTES:
            raise ApiError(413, "PAYLOAD_TOO_LARGE")
        chunks.append(chunk)
    return b"".join(chunks)


def _header_values(scope: Scope, name: bytes) -> list[str]:
    return [bytes(value).decode("latin-1") for key, value in scope.get("headers", []) if key.lower() == name]


class RequestContextMiddleware:
    """Binds the request id, answers every unhandled failure, and writes the access records."""

    def __init__(self, app: AsgiApp, log: FilteringBoundLogger, record_access: AccessRecorder) -> None:
        self._app = app
        self._log = log
        self._record_access = record_access

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Wrap one HTTP request."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        presented = _header_values(scope, b"x-request-id")
        request_id = presented[0] if presented and is_canonical_uuid(presented[0]) else str(uuid.uuid4())
        scope[REQUEST_ID_KEY] = request_id
        started = time.monotonic()
        status: list[int] = []

        async def sending(message: Message) -> None:
            if message["type"] == "http.response.start":
                status.append(int(message["status"]))
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"]
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message["headers"] = headers
            await send(message)

        try:
            if len(presented) > 1:
                refusal = validation_error(ErrorDetail(REQUEST_ID_HEADER, "DUPLICATE"))
                await envelope(refusal, request_id)(scope, receive, sending)
            else:
                await self._app(scope, receive, sending)
        except Exception as error:  # Every failure of the app ends here, as one 500 envelope.
            self._log.error(UNHANDLED_EXCEPTION, exception_type=type(error).__name__, request_id=request_id)
            if not status:
                failure = ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
                await envelope(failure, request_id)(scope, receive, sending)
        template = getattr(scope.get("route"), "path", None)
        http_status = status[0] if status else HTTP_SERVER_ERROR
        self._log.info(
            HTTP_REQUEST,
            method=scope.get("method", ""),
            route=template if isinstance(template, str) else UNMATCHED,
            http_status=http_status,
            duration_ms=round((time.monotonic() - started) * 1000),
            request_id=request_id,
        )
        if isinstance(template, str):
            await self._record(template, http_status, _credential_of(scope), request_id)

    async def _record(self, template: str, status: int, credential_id: str | None, request_id: str) -> None:
        """One `access_log` row; a failure to write it is one warning line, never a changed response."""
        try:
            await run_in_threadpool(self._record_access, template, status, credential_id)
        except Exception as error:  # The response has gone out; the row is the only thing lost.
            self._log.warning(
                ACCESS_NOT_RECORDED,
                route=template,
                exception_type=type(error).__name__,
                request_id=request_id,
            )
