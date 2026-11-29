"""Tag `health`: `/healthz` and `/readyz`. Both ignore their query string, since probes add cache
busters (SPEC_DECISIONS 41), and need no token."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.routing import answers, document
from onepledge_bank_agent.interface.services import ApiServices

TAG = "health"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""

    @router.get("/healthz", tags=[TAG], operation_id="liveness")
    def liveness() -> JSONResponse:
        return document(documents.health(services.bank.code))

    @router.get("/readyz", tags=[TAG], operation_id="readiness", responses=answers(503))
    def readiness() -> JSONResponse:
        services.ready()
        return document(documents.health(services.bank.code))
