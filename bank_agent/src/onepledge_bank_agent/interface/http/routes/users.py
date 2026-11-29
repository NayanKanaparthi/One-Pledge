"""Tag `users`: user administration by an ADMIN (SPEC 16.1, 18.2).

An ADMIN cannot deactivate or demote the last active ADMIN (409 `LAST_ADMIN`) and cannot change their
own role (403, audited). Passwords are hashed by the use case and never returned, logged or audited.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.users import CreateUserCommand, UpdateUserCommand
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.users import UserChange, UserProfile
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.bodies import json_body
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.models import UserCreateBody, UserUpdateBody
from onepledge_bank_agent.interface.http.query import path_id
from onepledge_bank_agent.interface.http.routing import answers, blocking, document, paged, parameters
from onepledge_bank_agent.interface.services import ApiServices

TAG = "users"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    users = services.users

    @router.get(
        "/v1/users",
        tags=[TAG],
        operation_id="listUsers",
        responses=answers(401, 403, 422),
        dependencies=[Depends(caller_of(services, Operation.LIST_USERS))],
    )
    def list_users(request: Request) -> JSONResponse:
        query = paged(request)
        window = query.window()
        query.finish()
        return document(documents.page(users.page.execute(window), documents.user))

    @router.post(
        "/v1/users",
        tags=[TAG],
        operation_id="createUser",
        status_code=201,
        responses=answers(401, 403, 409, 422),
    )
    async def create_user(
        request: Request, caller: Annotated[Caller, Depends(caller_of(services, Operation.CREATE_USER))]
    ) -> JSONResponse:
        body = await json_body(request, UserCreateBody, parameters(request))
        profile = UserProfile(body.email, body.display_name, Role(body.role))
        created = await blocking(
            users.create.execute, CreateUserCommand(profile, body.password, caller.requester)
        )
        return document(documents.user(created), 201)

    @router.patch(
        "/v1/users/{user_id}",
        tags=[TAG],
        operation_id="updateUser",
        responses=answers(401, 403, 404, 409, 422),
    )
    async def update_user(
        user_id: str,
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.UPDATE_USER))],
    ) -> JSONResponse:
        body = await json_body(request, UserUpdateBody, parameters(request))
        change = UserChange(
            body.display_name, Role(body.role) if body.role is not None else None, body.active, body.password
        )
        command = UpdateUserCommand(path_id(user_id, "user_id"), change, caller.requester)
        return document(documents.user(await blocking(users.update.execute, command)))
