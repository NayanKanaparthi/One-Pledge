"""Tag `facilities`: `GET /v1/facilities`."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.dependencies import caller_of
from onepledge_bank_agent.interface.http.routing import answers, document, paged
from onepledge_bank_agent.interface.services import ApiServices

TAG = "facilities"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    reader = caller_of(services, Operation.LIST_FACILITIES)

    @router.get(
        "/v1/facilities",
        tags=[TAG],
        operation_id="listFacilities",
        responses=answers(401, 403, 422),
        dependencies=[Depends(reader)],
    )
    def list_facilities(request: Request) -> JSONResponse:
        query = paged(request)
        window = query.window()
        query.finish()
        found = services.reads.facilities.execute(window)
        return document(documents.page(found, documents.facility))
