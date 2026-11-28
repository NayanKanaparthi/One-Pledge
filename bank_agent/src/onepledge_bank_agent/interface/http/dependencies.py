"""Authentication and authorisation of a call, steps 2 and 3 of SPEC_DECISIONS 66 (SPEC 16.2, 16.3).

Each protected route depends on `caller_of(services, operation)`: the bearer token is read from the one
`Authorization` header (a repeated one is 401, SPEC_DECISIONS 112.8), `AuthenticateRequest` turns it
into the requester (any failure: 401 `UNAUTHENTICATED` with `WWW-Authenticate: Bearer`), then
`Authoriser` lets the role through or answers 403 `FORBIDDEN` after auditing `ACCESS_DENIED`. Nothing
about the body or the parameters is looked at before both have passed. A 401 is logged as a warning
with the route template (it changes nothing; SPEC_DECISIONS 143).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request

from onepledge_bank_agent.application.events import LogEvent
from onepledge_bank_agent.application.login import Authenticated
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.domain.audit import Actor
from onepledge_bank_agent.domain.errors import UnauthenticatedError
from onepledge_bank_agent.domain.text_rules import ascii_lower
from onepledge_bank_agent.domain.users import User
from onepledge_bank_agent.infrastructure.logging import StructlogOperationalLog
from onepledge_bank_agent.interface.http.middleware import CALLER_KEY, request_id_in
from onepledge_bank_agent.interface.services import ApiServices

BEARER_SCHEME = "bearer"
_log = StructlogOperationalLog("onepledge_bank_agent.http")


@dataclass(frozen=True)
class Caller:
    """The signed in user of one call, allowed by the matrix to call its route."""

    requester: Requester
    user: User

    @property
    def actor(self) -> Actor:
        """The acting user."""
        return self.requester.actor


def bearer_token(request: Request) -> str | None:
    """The token of the one `Authorization: Bearer` header; None when there is none or it is not Bearer."""
    values = request.headers.getlist("Authorization")
    if len(values) > 1:
        raise UnauthenticatedError
    if not values:
        return None
    scheme, _, token = values[0].strip(" \t").partition(" ")
    if ascii_lower(scheme) != BEARER_SCHEME:
        return None
    return token.strip(" \t") or None


def caller_of(services: ApiServices, operation: Operation) -> Callable[[Request], Caller]:
    """The dependency of a route serving `operation` (the route's own row, SPEC 18.2)."""
    route = services.policy.route(operation)

    def dependency(request: Request) -> Caller:
        request_id = request_id_in(request.scope)
        try:
            found = services.authenticate.execute(bearer_token(request), request_id)
        except UnauthenticatedError:
            _log.warning(LogEvent.REQUEST_UNAUTHENTICATED, method=route.method, route=route.template)
            raise
        request.scope[CALLER_KEY] = found
        services.authoriser.require(found.requester, operation)
        return Caller(found.requester, found.user)

    return dependency


def caller_in(request: Request) -> Authenticated | None:
    """The authenticated caller of a request, once authentication has run."""
    found = request.scope.get(CALLER_KEY)
    return found if isinstance(found, Authenticated) else None
