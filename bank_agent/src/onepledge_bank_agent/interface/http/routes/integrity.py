"""Tag `integrity`: the live report, a deep verification and a requested registry sync (SPEC 14.1,
15.5, 15.6).

A sync whose registry could not be read answers with the dependency's error (502 or 503, nothing
changed). A sync that took in only part of the outbox answers 200 with what it took in: `SyncResult`
has no field for the rest, and the integrity report shows what is waiting (SPEC_DECISIONS 145).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.integrity_document import report_json
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.routing import answers, document, no_parameters
from onepledge_bank_agent.interface.services import ApiServices

TAG = "integrity"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    actions = services.actions

    @router.get(
        "/v1/integrity",
        tags=[TAG],
        operation_id="getIntegrity",
        responses=answers(401, 422),
        dependencies=[Depends(caller_of(services, Operation.GET_INTEGRITY))],
    )
    def get_integrity(request: Request) -> JSONResponse:
        no_parameters(request)
        return document(report_json(actions.report.execute()))

    @router.post(
        "/v1/integrity/verify",
        tags=[TAG],
        operation_id="runDeepVerification",
        responses=answers(401, 403, 422, 502, 503),
    )
    def run_deep_verification(
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.RUN_DEEP_VERIFICATION))],
    ) -> JSONResponse:
        no_parameters(request)
        return document(report_json(actions.verify.execute(caller.requester)))

    @router.post(
        "/v1/registry/sync",
        tags=[TAG],
        operation_id="syncRegistry",
        responses=answers(401, 403, 422, 502, 503),
    )
    def sync_registry(
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.SYNC_REGISTRY))],
    ) -> JSONResponse:
        no_parameters(request)
        result = actions.sync.requested(caller.requester)
        if result.failure is not None:
            raise result.failure
        return document(documents.sync_result(result))
