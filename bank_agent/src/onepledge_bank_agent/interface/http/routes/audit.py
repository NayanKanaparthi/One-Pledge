"""Tag `audit`: `GET /v1/audit-log`, entries after `after_seq` in seq order (SPEC 17.1, 17.4).

Each read is itself audited as `AUDIT_LOG_VIEWED` with the names of the filters used, never their values.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.read_models import AuditFilter
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.dependencies import Caller, caller_of
from onepledge_bank_agent.interface.http.query import MAX_SEQ
from onepledge_bank_agent.interface.http.routing import answers, document, paged
from onepledge_bank_agent.interface.services import ApiServices

TAG = "audit"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""

    @router.get("/v1/audit-log", tags=[TAG], operation_id="listAuditLog", responses=answers(401, 403, 422))
    def list_audit_log(
        request: Request, caller: Annotated[Caller, Depends(caller_of(services, Operation.LIST_AUDIT_LOG))]
    ) -> JSONResponse:
        query = paged(request, "after_seq", "action", "object_type", "object_id", "actor_user_id")
        where = AuditFilter(
            query.integer("after_seq", 0, 0, MAX_SEQ),
            query.code("action"),
            query.code("object_type"),
            query.uuid("object_id"),
            query.uuid("actor_user_id"),
        )
        window = query.window()
        query.finish()
        found = services.reads.audit.execute(where, window, caller.requester)
        return document(documents.page(found, documents.audit_entry))
