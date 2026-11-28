"""Tag `loans`: the loan list, the search by VIN or loan number, one loan, its lineage and the
resubmission of a cleared conflict (SPEC 14.6, 17.3).

The search takes its values in the body so a VIN never appears in a URL or an access record; it is
never logged or audited (`LoanSearch` has no value in its repr).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.read_models import LoanFilter, LoanSearch
from onepledge_bank_agent.application.resubmit_loan import ResubmitCommand
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.enums import LoanState
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.bodies import json_body
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.models import LoanSearchBody
from onepledge_bank_agent.interface.http.query import path_id
from onepledge_bank_agent.interface.http.routing import (
    answers,
    blocking,
    document,
    no_parameters,
    paged,
    parameters,
)
from onepledge_bank_agent.interface.services import ApiServices

TAG = "loans"

LOAN_ID = "loan_id"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    _reading(router, services)
    _loan(router, services)


def _reading(router: APIRouter, services: ApiServices) -> None:
    reads = services.reads

    @router.get(
        "/v1/loans",
        tags=[TAG],
        operation_id="listLoans",
        responses=answers(401, 403, 422),
        dependencies=[Depends(caller_of(services, Operation.LIST_LOANS))],
    )
    def list_loans(request: Request) -> JSONResponse:
        query = paged(request, "facility_id", "state", "submission_id")
        where = LoanFilter(
            query.uuid("facility_id"), query.choice("state", LoanState), query.uuid("submission_id")
        )
        window = query.window()
        query.finish()
        return document(documents.page(reads.loans.execute(where, window), documents.loan))

    @router.post(
        "/v1/loans/search",
        tags=[TAG],
        operation_id="searchLoans",
        responses=answers(401, 403, 422),
        dependencies=[Depends(caller_of(services, Operation.SEARCH_LOANS))],
    )
    async def search_loans(request: Request) -> JSONResponse:
        body = await json_body(request, LoanSearchBody, parameters(request))
        found = await blocking(reads.search.execute, LoanSearch(body.vin, body.lender_loan_number))
        return document(documents.page(found, documents.loan))


def _loan(router: APIRouter, services: ApiServices) -> None:
    reads = services.reads

    @router.get(
        "/v1/loans/{loan_id}",
        tags=[TAG],
        operation_id="getLoan",
        responses=answers(401, 403, 404, 422),
        dependencies=[Depends(caller_of(services, Operation.GET_LOAN))],
    )
    def get_loan(loan_id: str, request: Request) -> JSONResponse:
        no_parameters(request)
        return document(documents.loan(reads.loan.execute(path_id(loan_id, LOAN_ID))))

    @router.get(
        "/v1/loans/{loan_id}/lineage",
        tags=[TAG],
        operation_id="getLoanLineage",
        responses=answers(401, 403, 404, 422),
    )
    def get_loan_lineage(
        loan_id: str,
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.GET_LOAN_LINEAGE))],
    ) -> JSONResponse:
        no_parameters(request)
        found = reads.lineage.execute(path_id(loan_id, LOAN_ID), caller.requester)
        return document(documents.lineage(found))

    @router.post(
        "/v1/loans/{loan_id}/resubmit",
        tags=[TAG],
        operation_id="resubmitLoan",
        responses=answers(401, 403, 404, 409, 422, 502, 503),
    )
    def resubmit_loan(
        loan_id: str,
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.RESUBMIT_LOAN))],
    ) -> JSONResponse:
        no_parameters(request)
        loan = services.actions.resubmit.execute(ResubmitCommand(path_id(loan_id, LOAN_ID), caller.requester))
        return document(documents.loan(reads.loan.execute(loan.loan_id)))
