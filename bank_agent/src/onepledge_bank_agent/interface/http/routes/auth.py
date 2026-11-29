"""Tag `auth`: `POST /v1/auth/login` and `GET /v1/auth/me` (SPEC 16.2)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.login import LoginCommand
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.bodies import json_body
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.middleware import request_id_in
from onepledge_bank_agent.interface.http.models import LoginBody
from onepledge_bank_agent.interface.http.routing import answers, blocking, document, no_parameters, parameters
from onepledge_bank_agent.interface.services import ApiServices

TAG = "auth"


def bank_document(services: ApiServices) -> documents.Document:
    """`BankInfo` of this bank."""
    return documents.bank(services.bank.code, services.bank.name)


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    signed_in = caller_of(services, Operation.GET_CURRENT_USER)

    @router.post("/v1/auth/login", tags=[TAG], operation_id="login", responses=answers(401, 422, 429))
    async def login(request: Request) -> JSONResponse:
        body = await json_body(request, LoginBody, parameters(request))
        client = request.client.host if request.client is not None else None
        command = LoginCommand(body.email, body.password, client, request_id_in(request.scope))
        result = await blocking(services.login.execute, command)
        return document(documents.login(result, bank_document(services)))

    @router.get("/v1/auth/me", tags=[TAG], operation_id="getCurrentUser", responses=answers(401, 422))
    def me(request: Request, caller: Annotated[Caller, Depends(signed_in)]) -> JSONResponse:
        no_parameters(request)
        return document(documents.session(caller.user, bank_document(services)))
