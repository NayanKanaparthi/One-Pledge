"""What every router shares: the statuses a route declares, its parameters and its JSON answer.

A route never contains a rule (SPEC 18.1): it validates, builds a command, calls one use case (in the
thread pool, since the use cases block on the database) and maps the result. Each route declares
exactly the statuses its operation lists in `bank_agent.yaml`, which the contract test compares.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from onepledge_bank_agent.interface.http.documents import Document
from onepledge_bank_agent.interface.http.query import PAGING, QueryParameters


def answers(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """The error statuses a route declares besides its success status."""
    return {status: {"description": "ErrorResponse"} for status in statuses}


def parameters(request: Request, declared: Collection[str] = ()) -> QueryParameters:
    """The query string of a request against the parameters its route declares."""
    return QueryParameters(request.query_params.multi_items(), declared)


def paged(request: Request, *declared: str) -> QueryParameters:
    """The query string of a list route: its filters, `limit` and `offset`."""
    return parameters(request, (*declared, *PAGING))


def no_parameters(request: Request) -> None:
    """A route that declares no query parameter refuses any (SPEC_DECISIONS 22.1)."""
    parameters(request).finish()


def document(body: Document, status: int = 200) -> JSONResponse:
    """A JSON answer."""
    return JSONResponse(body, status_code=status)


async def blocking[**P, R](call: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    """Run a use case in the thread pool from an `async` route (one that streams its body)."""
    return await run_in_threadpool(call, *args, **kwargs)
