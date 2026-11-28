"""Tag `alerts`: the alert list, one alert, and its review (SPEC 14.5).

The route lets ANALYST and CREDIT_OFFICER through; `ReviewAlert` decides SUBMIT_POSITION, which only a
CREDIT_OFFICER may take (SPEC 8.6). `note` stays in the bank and is never logged.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.read_models import AlertFilter
from onepledge_bank_agent.application.review_alert import ReviewAction, ReviewCommand
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.enums import AlertStatus, BankPosition, MatchKind
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.bodies import json_body
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.models import AlertReviewBody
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

TAG = "alerts"

ALERT_ID = "alert_id"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    reads = services.reads

    @router.get(
        "/v1/alerts",
        tags=[TAG],
        operation_id="listAlerts",
        responses=answers(401, 403, 422),
        dependencies=[Depends(caller_of(services, Operation.LIST_ALERTS))],
    )
    def list_alerts(request: Request) -> JSONResponse:
        query = paged(request, "status", "match_kind", "loan_id")
        where = AlertFilter(
            query.choice("status", AlertStatus), query.choice("match_kind", MatchKind), query.uuid("loan_id")
        )
        window = query.window()
        query.finish()
        return document(documents.page(reads.alerts.execute(where, window), documents.alert))

    @router.get(
        "/v1/alerts/{alert_id}",
        tags=[TAG],
        operation_id="getAlert",
        responses=answers(401, 403, 404, 422),
        dependencies=[Depends(caller_of(services, Operation.GET_ALERT))],
    )
    def get_alert(alert_id: str, request: Request) -> JSONResponse:
        no_parameters(request)
        return document(documents.alert(reads.alert.execute(path_id(alert_id, ALERT_ID))))

    @router.post(
        "/v1/alerts/{alert_id}/review",
        tags=[TAG],
        operation_id="reviewAlert",
        responses=answers(401, 403, 404, 409, 422, 502, 503),
    )
    async def review_alert(
        alert_id: str,
        request: Request,
        caller: Annotated[Caller, Depends(caller_of(services, Operation.START_ALERT_REVIEW))],
    ) -> JSONResponse:
        body = await json_body(request, AlertReviewBody, parameters(request))
        position = BankPosition(body.position) if body.position is not None else None
        command = ReviewCommand(
            path_id(alert_id, ALERT_ID), ReviewAction(body.action), caller.requester, position, body.note
        )
        return document(documents.alert(await blocking(services.actions.review.execute, command)))
