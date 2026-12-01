"""The FastAPI application of the registry (`contracts/registry.yaml`).

WP5 serves `POST /v1/submissions` and `GET /healthz`. The health body is exactly the contract's
`Health` schema, without `test_double` (SPEC_DECISIONS 11). A submission answers with the
`SubmissionResult` bytes the use case stored (201, or 200 with `Idempotent-Replay: true` for a
replay), or with the `ErrorResponse` envelope. The app never redirects (a trailing slash is not
rewritten) and publishes no generated documentation routes.

`create_submission` checks in the layer 1 double's order: the API key, the body size, the
Content-Type, the JSON, unknown names, then the fields and the `Idempotency-Key` header together;
then the use case (replay, the semantic rules, the key version, the daily cap, the decision).
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from structlog.typing import FilteringBoundLogger

from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.submit_batch import SubmitBatch
from onepledge_registry.domain.canonical_json import canonical_sha256
from onepledge_registry.domain.errors import SubmissionError
from onepledge_registry.interface.plumbing import (
    HTTP_SERVER_ERROR,
    RequestContextMiddleware,
    api_error,
    envelope,
    header_values,
    read_limited_body,
    request_id_of,
    single_header,
)
from onepledge_registry.interface.wire import JSON_MEDIA_TYPE, ApiError, parse_json_object, parse_submission

SERVICE = "registry"
SUBMISSIONS_ROUTE = "/v1/submissions"
REPLAY_HEADER = "Idempotent-Replay"


@dataclass(frozen=True)
class UseCases:
    """The use cases the routes call."""

    authenticate: AuthenticateMember
    submit: SubmitBatch


def _install_error_handlers(app: FastAPI) -> None:
    async def business_error(request: Request, exc: Exception) -> Response:
        error = (
            api_error(exc)
            if isinstance(exc, SubmissionError)
            else ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
        )
        return envelope(error, request_id_of(request.scope))

    async def wire_error(request: Request, exc: Exception) -> Response:
        error = exc if isinstance(exc, ApiError) else ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
        return envelope(error, request_id_of(request.scope))

    app.add_exception_handler(SubmissionError, business_error)
    app.add_exception_handler(ApiError, wire_error)


def create_app(use_cases: UseCases, log: FilteringBoundLogger) -> FastAPI:
    """The registry app around its use cases."""
    app = FastAPI(
        title="OnePledge registry",
        redirect_slashes=False,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    _install_error_handlers(app)
    app.add_middleware(RequestContextMiddleware, log=log)

    @app.post(SUBMISSIONS_ROUTE)
    async def create_submission(request: Request) -> Response:
        api_key = single_header(request, "X-API-Key")
        member_id = await run_in_threadpool(use_cases.authenticate.run, api_key)
        body = await read_limited_body(request)
        document = parse_json_object(body, single_header(request, "Content-Type"))
        call = parse_submission(
            body, len(request.query_params) > 0, header_values(request, "Idempotency-Key")
        )
        # The strict model refused every float, so the parsed document is canonical JSON input.
        body_sha256 = canonical_sha256(document)
        outcome = await run_in_threadpool(
            use_cases.submit.run, member_id, call.idempotency_key, call.submission, body_sha256
        )
        if outcome.replay:
            return Response(
                outcome.body, status_code=200, media_type=JSON_MEDIA_TYPE, headers={REPLAY_HEADER: "true"}
            )
        return Response(outcome.body, status_code=201, media_type=JSON_MEDIA_TYPE)

    @app.get("/healthz")
    async def healthz() -> JSONResponse:
        return JSONResponse({"status": "ok", "service": SERVICE})

    return app
