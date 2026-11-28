"""Every error the app raises becomes the envelope of `bank_agent.yaml` (SPEC 4, 18.3).

A business error is mapped by `errors.failure_of`. The router's own answers keep their meaning in the
envelope: an unknown path (a trailing slash included, SPEC_DECISIONS 35) is 404 `NOT_FOUND`; a known
path with another method is 405 `METHOD_NOT_ALLOWED` with `Allow` naming every method of that path,
across all its routes (RFC 9110). Nothing of the request appears in any of them.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from starlette.exceptions import HTTPException
from starlette.routing import BaseRoute, Match

from onepledge_bank_agent.domain.errors import DomainError, NotFoundError, ValidationFailedError
from onepledge_bank_agent.interface.http.errors import MethodNotAllowedError, envelope, failure_of
from onepledge_bank_agent.interface.http.middleware import remember_failure, request_id_in

NOT_FOUND, METHOD_NOT_ALLOWED = 404, 405


def allowed_methods(routes: list[BaseRoute], scope: dict[str, object]) -> str:
    """Every method served on the path of `scope`, in a fixed order."""
    methods: set[str] = set()
    for route in routes:
        match, _ = route.matches({**scope, "method": ""})
        found = getattr(route, "methods", None)
        if match is not Match.NONE and isinstance(found, set | frozenset):
            methods |= {str(method) for method in found}
    return ", ".join(sorted(methods))


def _answer(request: Request, error: DomainError) -> Response:
    failure = failure_of(error)
    remember_failure(request.scope, failure, error)
    return envelope(failure, request_id_in(request.scope))


def install_handlers(app: FastAPI) -> None:
    """The handlers of business errors, of the router's 404 and 405, and of framework validation."""

    async def domain_error(request: Request, exc: Exception) -> Response:
        return _answer(request, exc if isinstance(exc, DomainError) else DomainError())

    async def http_error(request: Request, exc: Exception) -> Response:
        status = exc.status_code if isinstance(exc, HTTPException) else NOT_FOUND
        if status == METHOD_NOT_ALLOWED:
            allow = allowed_methods(app.router.routes, dict(request.scope))
            return _answer(request, MethodNotAllowedError(allow))
        if status == NOT_FOUND:
            return _answer(request, NotFoundError())
        return _answer(request, DomainError())

    async def framework_validation(request: Request, exc: Exception) -> Response:
        # Routes declare no typed parameter, so this is not reached; were it reached, nothing is echoed.
        return _answer(request, ValidationFailedError())

    app.add_exception_handler(DomainError, domain_error)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, framework_validation)
