"""The FastAPI application of the registry (`contracts/registry.yaml`).

WP5 serves `POST /v1/submissions` and `GET /healthz`; WP6 adds the four routes the bank uses after
a submission: `GET /v1/certificates/{certificate_id}`, `GET /v1/checkpoints/latest`,
`GET /v1/outbox` and `POST /v1/outbox/{message_id}/ack` (BUILD_INSTRUCTIONS C6). The health body is
exactly the contract's `Health` schema, without `test_double` (SPEC_DECISIONS 11). A submission
answers with the `SubmissionResult` bytes the use case stored (201, or 200 with
`Idempotent-Replay: true` for a replay), or with the `ErrorResponse` envelope. The app never
redirects (a trailing slash is not rewritten) and publishes no generated documentation routes.

`create_submission` checks in the layer 1 double's order: the API key, the body size, the
Content-Type, the JSON, unknown names, then the fields and the `Idempotency-Key` header together;
then the use case (replay, the semantic rules, the key version, the daily cap, the decision).
The four delivery routes check the API key, the body size, then the query string, then look the
record up, as the double's `_Guard.enter` does; a record of another member is a 404.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from structlog.typing import FilteringBoundLogger

from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.deliver_outbox import DeliverOutbox
from onepledge_registry.application.fetch_certificate import FetchCertificate
from onepledge_registry.application.fetch_latest_checkpoint import FetchLatestCheckpoint
from onepledge_registry.application.submit_batch import SubmitBatch
from onepledge_registry.domain.canonical_json import canonical_sha256
from onepledge_registry.domain.errors import RequestError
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
from onepledge_registry.interface.wire import (
    JSON_MEDIA_TYPE,
    ApiError,
    outbox_limit,
    parse_json_object,
    parse_submission,
    refuse_query,
)

SERVICE = "registry"
SUBMISSIONS_ROUTE = "/v1/submissions"
REPLAY_HEADER = "Idempotent-Replay"


@dataclass(frozen=True)
class UseCases:
    """The use cases the routes call."""

    authenticate: AuthenticateMember
    submit: SubmitBatch
    fetch_certificate: FetchCertificate
    fetch_latest_checkpoint: FetchLatestCheckpoint
    deliver_outbox: DeliverOutbox


def _install_error_handlers(app: FastAPI) -> None:
    async def business_error(request: Request, exc: Exception) -> Response:
        error = (
            api_error(exc) if isinstance(exc, RequestError) else ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
        )
        return envelope(error, request_id_of(request.scope))

    async def wire_error(request: Request, exc: Exception) -> Response:
        error = exc if isinstance(exc, ApiError) else ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
        return envelope(error, request_id_of(request.scope))

    app.add_exception_handler(RequestError, business_error)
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
    _mount_submissions(app, use_cases)
    _mount_delivery(app, use_cases)

    @app.get("/healthz")
    async def healthz() -> JSONResponse:
        return JSONResponse({"status": "ok", "service": SERVICE})

    return app


async def _admit(request: Request, use_cases: UseCases) -> str:
    """The caller's member id, then the body within its size limit (read and dropped on these routes)."""
    api_key = single_header(request, "X-API-Key")
    member_id = await run_in_threadpool(use_cases.authenticate.run, api_key)
    await read_limited_body(request)
    return member_id


def _mount_submissions(app: FastAPI, use_cases: UseCases) -> None:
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


def _mount_delivery(app: FastAPI, use_cases: UseCases) -> None:
    @app.get("/v1/certificates/{certificate_id}")
    async def get_certificate(certificate_id: str, request: Request) -> JSONResponse:
        member_id = await _admit(request, use_cases)
        refuse_query(request.query_params.multi_items())
        certificate = await run_in_threadpool(use_cases.fetch_certificate.run, member_id, certificate_id)
        return JSONResponse(certificate.to_json())

    @app.get("/v1/checkpoints/latest")
    async def get_latest_checkpoint(request: Request) -> JSONResponse:
        await _admit(request, use_cases)
        refuse_query(request.query_params.multi_items())
        checkpoint = await run_in_threadpool(use_cases.fetch_latest_checkpoint.run)
        return JSONResponse(checkpoint.to_json())

    @app.get("/v1/outbox")
    async def list_outbox(request: Request) -> JSONResponse:
        member_id = await _admit(request, use_cases)
        limit = outbox_limit(request.query_params.multi_items())
        page = await run_in_threadpool(use_cases.deliver_outbox.page, member_id, limit)
        return JSONResponse(page.to_json())

    @app.post("/v1/outbox/{message_id}/ack")
    async def ack_outbox_message(message_id: str, request: Request) -> Response:
        member_id = await _admit(request, use_cases)
        refuse_query(request.query_params.multi_items())
        await run_in_threadpool(use_cases.deliver_outbox.ack, member_id, message_id)
        return Response(status_code=204)
