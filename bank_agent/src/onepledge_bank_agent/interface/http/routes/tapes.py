"""Tag `tapes`: uploads, the submission list and detail, row outcomes, retries and release instructions
(SPEC 10.1, 13.7, 18.2).

An upload is authorised twice: here for the route (ANALYST or CREDIT_OFFICER), and by `IngestTape` for
its kind once the form is read (a RELEASE tape needs a CREDIT_OFFICER). A file over the limit is refused
while it streams in and audited with what was known of it (SPEC 10.1 step 2).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.create_release_instruction import ReleaseCommand
from onepledge_bank_agent.application.ingest_tape import IngestCommand, UploadRefusal
from onepledge_bank_agent.application.read_models import TapeFilter
from onepledge_bank_agent.application.retry_tape import RetryCommand
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.enums import RowDisposition, TapeKind, TapeStatus
from onepledge_bank_agent.domain.errors import ErrorDetail, TapeTooLargeError, ValidationFailedError
from onepledge_bank_agent.domain.tape import TapeSubmission
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.bodies import json_body
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.middleware import request_id_in
from onepledge_bank_agent.interface.http.models import BodyIssueError, ReleaseBody, iso_date
from onepledge_bank_agent.interface.http.query import QueryParameters, canonical_uuid, path_id
from onepledge_bank_agent.interface.http.routing import (
    answers,
    blocking,
    document,
    no_parameters,
    paged,
    parameters,
)
from onepledge_bank_agent.interface.http.uploads import UploadForm, UploadTooLargeError, read_upload
from onepledge_bank_agent.interface.services import ApiServices

TAG = "tapes"

SUBMISSION_ID = "submission_id"


def known_kind(form: UploadForm) -> TapeKind | None:
    """The kind of an upload, when the form named a valid one before it was cut off."""
    text = form.fields.get("kind", "")
    return TapeKind(text) if text in TapeKind.__members__ else None


def upload_command(form: UploadForm, caller: Caller, request_id: str) -> IngestCommand:
    """The intake command of a complete form; every field problem is reported in one 422."""
    query = QueryParameters(list(form.fields.items()), ("facility_id", "kind", "as_of_date"))
    facility_id, kind = query.uuid("facility_id"), query.choice("kind", TapeKind)
    query.finish()
    try:
        as_of = iso_date(form.fields["as_of_date"])
    except BodyIssueError as error:
        raise ValidationFailedError((ErrorDetail("as_of_date", str(error)),)) from None
    if facility_id is None or kind is None or form.data is None:
        raise ValidationFailedError((ErrorDetail("body", "REQUIRED"),))
    return IngestCommand(
        facility_id, kind, as_of, form.file_name or "", bytes(form.data), caller.actor, request_id=request_id
    )


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    _upload(router, services)
    _reading(router, services)
    _actions(router, services)


def _accepted(services: ApiServices, tape: TapeSubmission) -> JSONResponse:
    """202 with the submission as it now stands."""
    return document(documents.tape(services.reads.tape.execute(tape.submission_id)), 202)


def _upload(router: APIRouter, services: ApiServices) -> None:
    actions = services.actions

    @router.post(
        "/v1/tapes",
        tags=[TAG],
        operation_id="uploadTape",
        status_code=202,
        responses=answers(401, 403, 404, 409, 413, 422),
    )
    async def upload_tape(
        request: Request, caller: Annotated[Caller, Depends(caller_of(services, Operation.UPLOAD_TAPE))]
    ) -> JSONResponse:
        request_id = request_id_in(request.scope)
        try:
            form = await read_upload(request)
        except UploadTooLargeError as error:
            refusal = UploadRefusal(
                caller.actor,
                TapeTooLargeError(),
                known_kind(error.form),
                error.form.file_sha256(),
                request_id,
            )
            await blocking(actions.ingest.refuse, refusal)
            raise TapeTooLargeError from None
        no_parameters(request)
        tape = await blocking(actions.ingest.execute, upload_command(form, caller, request_id))
        return await blocking(_accepted, services, tape)


def _reading(router: APIRouter, services: ApiServices) -> None:
    reads = services.reads

    @router.get(
        "/v1/tapes",
        tags=[TAG],
        operation_id="listTapes",
        responses=answers(401, 403, 422),
        dependencies=[Depends(caller_of(services, Operation.LIST_TAPES))],
    )
    def list_tapes(request: Request) -> JSONResponse:
        query = paged(request, "facility_id", "status", "kind")
        where = TapeFilter(
            query.uuid("facility_id"), query.choice("status", TapeStatus), query.choice("kind", TapeKind)
        )
        window = query.window()
        query.finish()
        return document(documents.page(reads.tapes.execute(where, window), documents.tape))

    @router.get(
        "/v1/tapes/{submission_id}",
        tags=[TAG],
        operation_id="getTape",
        responses=answers(401, 403, 404, 422),
        dependencies=[Depends(caller_of(services, Operation.GET_TAPE))],
    )
    def get_tape(submission_id: str, request: Request) -> JSONResponse:
        no_parameters(request)
        return document(documents.tape(reads.tape.execute(path_id(submission_id, SUBMISSION_ID))))

    @router.get(
        "/v1/tapes/{submission_id}/items",
        tags=[TAG],
        operation_id="listTapeItems",
        responses=answers(401, 403, 404, 422),
        dependencies=[Depends(caller_of(services, Operation.LIST_TAPE_ITEMS))],
    )
    def list_tape_items(submission_id: str, request: Request) -> JSONResponse:
        query = paged(request, "disposition")
        disposition, window = query.choice("disposition", RowDisposition), query.window()
        query.finish()
        found = reads.tape_items.execute(path_id(submission_id, SUBMISSION_ID), disposition, window)
        return document(documents.page(found, documents.tape_item))


def _actions(router: APIRouter, services: ApiServices) -> None:
    actions = services.actions

    @router.post(
        "/v1/tapes/{submission_id}/retry",
        tags=[TAG],
        operation_id="retryTape",
        status_code=202,
        responses=answers(401, 403, 404, 409, 422),
    )
    def retry_tape(
        submission_id: str,
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.RETRY_TAPE))],
    ) -> JSONResponse:
        no_parameters(request)
        command = RetryCommand(path_id(submission_id, SUBMISSION_ID), caller.requester)
        return _accepted(services, actions.retry.execute(command))

    @router.post(
        "/v1/releases",
        tags=[TAG],
        operation_id="createRelease",
        status_code=202,
        responses=answers(401, 403, 404, 409, 422),
    )
    async def create_release(
        request: Request, caller: Annotated[Caller, Depends(caller_of(services, Operation.CREATE_RELEASE))]
    ) -> JSONResponse:
        body = await json_body(request, ReleaseBody, parameters(request))
        command = ReleaseCommand(
            canonical_uuid(body.facility_id, "facility_id"),
            iso_date(body.as_of_date),
            tuple(uuid.UUID(loan_id) for loan_id in body.loan_ids),
            caller.requester,
        )
        tape = await blocking(actions.release.execute, command)
        return await blocking(_accepted, services, tape)
