"""Request ids, security headers, the one failure record and the access record (SPEC 16.5, 16.6).

`RequestMiddleware` is the outermost layer of the app. For every HTTP request it:

1. refuses a repeated `X-Request-ID` with 422 DUPLICATE before routing (SPEC_DECISIONS 112.8);
2. takes the caller's `X-Request-ID` when it is a canonical UUID, else makes one (SPEC_DECISIONS 75), and
   binds it for every log record and outbound call of the request until both records below are written
   (SPEC_DECISIONS 36);
3. writes `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` and `X-Request-ID` on every
   response, whoever built it;
4. answers any exception nothing else handled with the 500 envelope and nothing more;
5. writes one failure record for a response of status 500 or above (`error` for 500, `warning` for the
   others) with `error_code`, `http_status`, `request_id` and `exception_type` (SPEC_DECISIONS 22.3, 66);
6. writes one access record: method, route template (never the path), status, duration, user id and role.

A client that hangs up before its request is complete gets one `client_disconnected` info record and
nothing else (SPEC_DECISIONS 75).
"""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from dataclasses import dataclass
from typing import Any

from starlette.requests import ClientDisconnect

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.login import Authenticated
from onepledge_bank_agent.domain.errors import DomainError, ErrorDetail, ValidationFailedError
from onepledge_bank_agent.infrastructure.logging import StructlogOperationalLog
from onepledge_bank_agent.infrastructure.request_context import bound_request_id
from onepledge_bank_agent.interface.http.errors import (
    INTERNAL_ERROR,
    REQUEST_ID_HEADER,
    SECURITY_HEADERS,
    STATUS,
    ApiFailure,
    envelope,
    failure_of,
)

type Scope = MutableMapping[str, Any]
type Message = MutableMapping[str, Any]
type Receive = Callable[[], Awaitable[Message]]
type Send = Callable[[Message], Awaitable[None]]
type AsgiApp = Callable[[Scope, Receive, Send], Awaitable[None]]

REQUEST_ID_KEY = "onepledge.request_id"
CALLER_KEY = "onepledge.caller"
FAILURE_KEY = "onepledge.failure"
UNMATCHED = "unmatched"
SERVER_ERROR = 500
_CANONICAL = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_OWN_HEADERS = frozenset(name.lower().encode("latin-1") for name in (*SECURITY_HEADERS, REQUEST_ID_HEADER))
_log = StructlogOperationalLog("onepledge_bank_agent.http")


@dataclass(frozen=True)
class Failure:
    """What a response of status 500 or above is about: the code of its body and the exception type."""

    error_code: str
    exception_type: str
    cause: BaseException | None = None


def remember_failure(scope: Scope, failure: ApiFailure, error: BaseException) -> None:
    """Keep what a 5xx answer is about, for the failure and access records of the middleware."""
    if failure.status >= SERVER_ERROR:
        cause = error if failure.status == SERVER_ERROR else None
        scope[FAILURE_KEY] = Failure(failure.code, type(error).__name__, cause)


def request_id_in(scope: Scope) -> str:
    """The request id the middleware bound for this request."""
    value = scope.get(REQUEST_ID_KEY)
    return value if isinstance(value, str) else str(uuid.uuid4())


def _header_values(scope: Scope, name: bytes) -> list[bytes]:
    return [bytes(value) for key, value in scope.get("headers", []) if bytes(key).lower() == name]


def caller_request_id(scope: Scope) -> str:
    """The caller's `X-Request-ID` when it is one canonical UUID, otherwise a new one."""
    values = _header_values(scope, b"x-request-id")
    if len(values) == 1:
        text = values[0].decode("latin-1")
        if _CANONICAL.fullmatch(text):
            return text
    return str(uuid.uuid4())


@dataclass
class _Exchange:
    """What the middleware saw of the response."""

    status: int = SERVER_ERROR
    started: bool = False


def _failure_facts(scope: Scope, status: int) -> dict[str, str]:
    """`error_code` and `exception_type` of a 5xx answer; empty below 500."""
    if status < SERVER_ERROR:
        return {}
    failure = scope.get(FAILURE_KEY)
    if isinstance(failure, Failure):
        return {"error_code": failure.error_code, "exception_type": failure.exception_type}
    return {"error_code": INTERNAL_ERROR, "exception_type": DomainError.__name__}


def _log_failure(scope: Scope, status: int) -> None:
    """The one failure record of a 5xx answer."""
    facts = _failure_facts(scope, status)
    failure = scope.get(FAILURE_KEY)
    cause = failure.cause if isinstance(failure, Failure) else None
    if cause is not None:
        _log.failure(LogEvent.INTERNAL_ERROR, cause, http_status=status, **facts)
    elif status == SERVER_ERROR:
        _log.warning(LogEvent.INTERNAL_ERROR, http_status=status, **facts)
    else:
        _log.warning(LogEvent.SERVER_ERROR, http_status=status, **facts)


def _access_record(scope: Scope, status: int, started: float) -> None:
    caller = scope.get(CALLER_KEY)
    actor = caller.requester.actor if isinstance(caller, Authenticated) else None
    route = scope.get("route")
    template = getattr(route, "path", None)
    _log.info(
        LogEvent.HTTP_REQUEST,
        method=str(scope.get("method", "")),
        route=template if isinstance(template, str) else UNMATCHED,
        http_status=status,
        duration_ms=round((time.monotonic() - started) * 1000),
        user_id=str(actor.user_id) if actor is not None and actor.user_id is not None else None,
        role=actor.role.value if actor is not None and actor.role is not None else None,
        **_failure_facts(scope, status),
    )


class RequestMiddleware:
    """The outermost layer of the bank agent's app (see the module docstring)."""

    def __init__(self, app: AsgiApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Wrap one HTTP request; other scopes (lifespan) pass through."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        request_id = caller_request_id(scope)
        scope[REQUEST_ID_KEY] = request_id
        with bound_request_id(uuid.UUID(request_id)):
            await self._exchange(scope, receive, send, request_id)

    async def _exchange(self, scope: Scope, receive: Receive, send: Send, request_id: str) -> None:
        started = time.monotonic()
        exchange = _Exchange()
        own = [
            (name.lower().encode("latin-1"), value.encode("latin-1"))
            for name, value in SECURITY_HEADERS.items()
        ]
        own.append((REQUEST_ID_HEADER.lower().encode("latin-1"), request_id.encode("latin-1")))

        async def sending(message: Message) -> None:
            if message["type"] == "http.response.start":
                exchange.started = True
                exchange.status = int(message["status"])
                kept = [(k, v) for k, v in message.get("headers", []) if bytes(k).lower() not in _OWN_HEADERS]
                message["headers"] = [*kept, *own]
            await send(message)

        try:
            if len(_header_values(scope, b"x-request-id")) > 1:
                await self._answer(
                    scope, ValidationFailedError((ErrorDetail(REQUEST_ID_HEADER, "DUPLICATE"),)), sending
                )
            else:
                await self._app(scope, receive, sending)
        except ClientDisconnect:
            _log.info(LogEvent.CLIENT_DISCONNECTED, method=str(scope.get("method", "")))
            return
        except Exception as error:  # the last resort: nothing of the error reaches the caller
            if exchange.started:
                _log.failure(
                    LogEvent.INTERNAL_ERROR, error, error_code=INTERNAL_ERROR, http_status=exchange.status
                )
            else:
                scope[FAILURE_KEY] = Failure(INTERNAL_ERROR, type(error).__name__, error)
                await envelope(ApiFailure(INTERNAL_ERROR, STATUS[INTERNAL_ERROR]), request_id)(
                    scope, receive, sending
                )
        if exchange.status >= SERVER_ERROR:
            _log_failure(scope, exchange.status)
        _access_record(scope, exchange.status, started)

    @staticmethod
    async def _answer(scope: Scope, error: DomainError, sending: Send) -> None:
        failure = failure_of(error)

        async def nothing() -> Message:
            return {"type": "http.disconnect"}

        await envelope(failure, request_id_in(scope))(scope, nothing, sending)
