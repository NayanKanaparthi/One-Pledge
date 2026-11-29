"""The app factory of the bank agent's HTTP API (`contracts/bank_agent.yaml`, SPEC 18).

One router per tag of the YAML, the error handlers, CORS for the console origins when configured, and
`RequestMiddleware` outermost. Slash redirection is off, so no answer is ever a redirect
(SPEC_DECISIONS 35). The generated documents (`/docs`, `/openapi.json`) exist only with
`EXPOSE_API_DOCS=true`.
"""

from __future__ import annotations

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from onepledge_bank_agent.infrastructure.serve_settings import ApiTunables
from onepledge_bank_agent.interface.http.handlers import install_handlers
from onepledge_bank_agent.interface.http.middleware import RequestMiddleware
from onepledge_bank_agent.interface.http.routes import (
    alerts,
    audit,
    auth,
    certificates,
    facilities,
    health,
    integrity,
    loans,
    tapes,
    users,
)
from onepledge_bank_agent.interface.services import ApiServices

TITLE = "OnePledge bank agent"
ROUTERS = (auth, facilities, tapes, loans, alerts, certificates, integrity, audit, users, health)
CORS_METHODS = ("GET", "POST", "PATCH")
CORS_HEADERS = ("Authorization", "Content-Type", "X-Request-ID")
EXPOSED_HEADERS = ("X-Request-ID", "Retry-After")


def create_app(services: ApiServices, tunables: ApiTunables) -> FastAPI:
    """The app around the use cases of one bank."""
    docs = tunables.expose_api_docs
    app = FastAPI(
        title=TITLE,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
        redirect_slashes=False,
    )
    for module in ROUTERS:  # on the app's own router, so `app.routes` lists every operation
        module.add_routes(app.router, services)
    install_handlers(app)
    if tunables.cors_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(tunables.cors_allowed_origins),
            allow_methods=list(CORS_METHODS),
            allow_headers=list(CORS_HEADERS),
            expose_headers=list(EXPOSED_HEADERS),
        )
    app.add_middleware(RequestMiddleware)
    return app
