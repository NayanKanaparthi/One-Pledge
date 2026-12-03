"""The FastAPI application of the registry (`contracts/registry.yaml`).

Every path of the contract is served:

- WP5: `POST /v1/submissions` and `GET /healthz`.
- WP6, the routes the bank uses after a submission (BUILD_INSTRUCTIONS C6):
  `GET /v1/certificates/{certificate_id}`, `GET /v1/checkpoints/latest`, `GET /v1/outbox` and
  `POST /v1/outbox/{message_id}/ack`.
- WP7: `GET /v1/submissions/{submission_id}`, `GET /v1/cases`,
  `POST /v1/cases/{case_id}/resolution` (SPEC_DECISIONS 22) and `GET /v1/ledger/events`.

The health body is exactly the contract's `Health` schema, without `test_double` (SPEC_DECISIONS
11). A submission answers with the `SubmissionResult` bytes the use case stored (201, or 200 with
`Idempotent-Replay: true` for a replay). Every refusal is the `ErrorResponse` envelope, an unknown
path (404 `NOT_FOUND`) and a wrong method (405 `METHOD_NOT_ALLOWED` with `Allow`) included, so no
framework default body reaches a caller. The app never redirects (a trailing slash is not
rewritten) and publishes no generated documentation routes.

Checks run in the layer 1 double's order. A route checks the API key (401), then the body size
(413); a body route then the Content-Type and the JSON, then unknown names alone, then every field
problem (422); a read route then its query string (422); then the use case. `GET /v1/ledger/events`
and `GET /v1/checkpoints/latest` also take the auditor key, every other route a member key only
(SPEC_DECISIONS 27). A record of another member is a 404. The credential that authenticated a
request is bound for its access record (SPEC_DECISIONS 28).
"""

from __future__ import annotations

from dataclasses import dataclass
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from structlog.typing import FilteringBoundLogger

from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.authenticate_reader import AuthenticateReader
from onepledge_registry.application.deliver_outbox import DeliverOutbox
from onepledge_registry.application.fetch_certificate import FetchCertificate
from onepledge_registry.application.fetch_latest_checkpoint import FetchLatestCheckpoint
from onepledge_registry.application.fetch_submission import FetchSubmission
from onepledge_registry.application.list_cases import ListCases
from onepledge_registry.application.read_ledger import ReadLedger
from onepledge_registry.application.record_access import RecordAccess
from onepledge_registry.application.resolve_case import ResolveCase
from onepledge_registry.application.submit_batch import SubmitBatch
from onepledge_registry.domain.canonical_json import canonical_sha256
from onepledge_registry.domain.errors import RequestError
from onepledge_registry.domain.members import ActiveCredential
from onepledge_registry.interface.plumbing import (
    HTTP_SERVER_ERROR,
    RequestContextMiddleware,
    api_error,
    bind_credential,
    envelope,
    header_values,
    read_limited_body,
    request_id_of,
    single_header,
)
from onepledge_registry.interface.wire import (
    JSON_MEDIA_TYPE,
    ApiError,
    case_query,
    ledger_query,
    outbox_limit,
    parse_json_object,
    parse_position,
    parse_submission,
    refuse_query,
)

SERVICE = "registry"
SUBMISSIONS_ROUTE = "/v1/submissions"
REPLAY_HEADER = "Idempotent-Replay"
HTTP_NOT_FOUND = 404
HTTP_METHOD_NOT_ALLOWED = 405
# Routing errors are raised by the framework with a status code; each is answered by the envelope.
_FRAMEWORK_STATUSES = tuple(
    status.value for status in HTTPStatus if status >= HTTPStatus.BAD_REQUEST and status != HTTP_SERVER_ERROR
)


@dataclass(frozen=True)
class UseCases:
    """The use cases the routes call, and the one that writes their access records."""

    authenticate: AuthenticateMember
    authenticate_reader: AuthenticateReader
    submit: SubmitBatch
    fetch_certificate: FetchCertificate
    fetch_latest_checkpoint: FetchLatestCheckpoint
    deliver_outbox: DeliverOutbox
    fetch_submission: FetchSubmission
    list_cases: ListCases
    resolve_case: ResolveCase
    read_ledger: ReadLedger
    record_access: RecordAccess


def _install_error_handlers(app: FastAPI) -> None:
    async def business_error(request: Request, exc: Exception) -> Response:
        error = (
            api_error(exc) if isinstance(exc, RequestError) else ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
        )
        return envelope(error, request_id_of(request.scope))

    async def wire_error(request: Request, exc: Exception) -> Response:
        error = exc if isinstance(exc, ApiError) else ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR")
        return envelope(error, request_id_of(request.scope))

    async def routing_error(request: Request, exc: Exception) -> Response:
        """404 NOT_FOUND, 405 METHOD_NOT_ALLOWED naming the route's methods in `Allow`, else 500."""
        status = getattr(exc, "status_code", HTTP_SERVER_ERROR)
        request_id = request_id_of(request.scope)
        if status == HTTP_METHOD_NOT_ALLOWED:
            headers = getattr(exc, "headers", None) or {}
            allow = {"Allow": headers["Allow"]} if "Allow" in headers else {}
            return envelope(ApiError(HTTP_METHOD_NOT_ALLOWED, "METHOD_NOT_ALLOWED"), request_id, allow)
        if status == HTTP_NOT_FOUND:
            return envelope(ApiError(HTTP_NOT_FOUND, "NOT_FOUND"), request_id)
        return envelope(ApiError(HTTP_SERVER_ERROR, "INTERNAL_ERROR"), request_id)

    app.add_exception_handler(RequestError, business_error)
    app.add_exception_handler(ApiError, wire_error)
    for status in _FRAMEWORK_STATUSES:
        app.add_exception_handler(status, routing_error)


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
    app.add_middleware(RequestContextMiddleware, log=log, record_access=use_cases.record_access.run)
    _mount_submissions(app, use_cases)
    _mount_delivery(app, use_cases)
    _mount_cases(app, use_cases)
    _mount_ledger(app, use_cases)

    @app.get("/healthz")
    async def healthz() -> JSONResponse:
        return JSONResponse({"status": "ok", "service": SERVICE})

    return app


async def _member(request: Request, use_cases: UseCases) -> str:
    """The caller's member id from its key (401 otherwise), bound for the access record."""
    caller = await run_in_threadpool(use_cases.authenticate.run, single_header(request, "X-API-Key"))
    bind_credential(request, caller.credential_id)
    return caller.member_id


async def _admit(request: Request, use_cases: UseCases) -> str:
    """The caller's member id, then the body within its size limit (read and dropped on these routes)."""
    member_id = await _member(request, use_cases)
    await read_limited_body(request)
    return member_id


async def _admit_reader(request: Request, use_cases: UseCases) -> ActiveCredential:
    """A member's or the auditor's credential, then the body within its size limit (read and dropped)."""
    api_key = single_header(request, "X-API-Key")
    reader = await run_in_threadpool(use_cases.authenticate_reader.run, api_key)
    bind_credential(request, reader.credential_id)
    await read_limited_body(request)
    return reader


def _mount_submissions(app: FastAPI, use_cases: UseCases) -> None:
    @app.post(SUBMISSIONS_ROUTE)
    async def create_submission(request: Request) -> Response:
        member_id = await _member(request, use_cases)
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

    @app.get("/v1/submissions/{submission_id}")
    async def get_submission(submission_id: str, request: Request) -> Response:
        member_id = await _admit(request, use_cases)
        refuse_query(request.query_params.multi_items())
        result = await run_in_threadpool(use_cases.fetch_submission.run, member_id, submission_id)
        return Response(result, status_code=200, media_type=JSON_MEDIA_TYPE)


def _mount_delivery(app: FastAPI, use_cases: UseCases) -> None:
    @app.get("/v1/certificates/{certificate_id}")
    async def get_certificate(certificate_id: str, request: Request) -> JSONResponse:
        member_id = await _admit(request, use_cases)
        refuse_query(request.query_params.multi_items())
        certificate = await run_in_threadpool(use_cases.fetch_certificate.run, member_id, certificate_id)
        return JSONResponse(certificate.to_json())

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


def _mount_cases(app: FastAPI, use_cases: UseCases) -> None:
    @app.get("/v1/cases")
    async def list_cases(request: Request) -> JSONResponse:
        member_id = await _admit(request, use_cases)
        query = case_query(request.query_params.multi_items())
        page = await run_in_threadpool(
            use_cases.list_cases.run, member_id, query.status, query.limit, query.offset
        )
        return JSONResponse(page.to_json())

    @app.post("/v1/cases/{case_id}/resolution")
    async def post_case_position(case_id: str, request: Request) -> JSONResponse:
        member_id = await _member(request, use_cases)
        body = await read_limited_body(request)
        parse_json_object(body, single_header(request, "Content-Type"))
        position = parse_position(body, request.query_params.multi_items())
        case = await run_in_threadpool(use_cases.resolve_case.run, member_id, case_id, position)
        return JSONResponse(case.view_for(member_id))


def _mount_ledger(app: FastAPI, use_cases: UseCases) -> None:
    @app.get("/v1/ledger/events")
    async def list_ledger_events(request: Request) -> JSONResponse:
        reader = await _admit_reader(request, use_cases)
        query = ledger_query(request.query_params.multi_items())
        page = await run_in_threadpool(
            use_cases.read_ledger.run, reader, query.after_seq, query.limit, query.full
        )
        return JSONResponse(page.to_json())

    @app.get("/v1/checkpoints/latest")
    async def get_latest_checkpoint(request: Request) -> JSONResponse:
        await _admit_reader(request, use_cases)
        refuse_query(request.query_params.multi_items())
        checkpoint = await run_in_threadpool(use_cases.fetch_latest_checkpoint.run)
        return JSONResponse(checkpoint.to_json())
