"""The app against `contracts/bank_agent.yaml`: routes, methods, status codes, `x-roles`, and the request
examples (SPEC 16.3, 18.1, 21.4; RUBRIC BANK-10).

The app is built by its own factory; no route is called here (the live answers of every endpoint are
validated by `tests/integration/test_api_flow.py` and the other API tests through
`bank_testkit.contract.problems`).
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute

from bank_testkit.contract import operations, schemas
from bank_testkit.data import CONTRACTS
from onepledge_bank_agent.domain.access_policy import AccessPolicy, Operation
from onepledge_bank_agent.infrastructure.serve_settings import ApiTunables
from onepledge_bank_agent.interface.http import models
from onepledge_bank_agent.interface.http.app import create_app
from onepledge_bank_agent.interface.services import ApiServices, BankIdentity

pytestmark = pytest.mark.contract
NOT_CALLED: Any = None
EXAMPLE_REQUESTS: dict[str, type[models.RequestBody]] = {
    "login.request.json": models.LoginBody,
    "release.request.json": models.ReleaseBody,
    "loan_search.request.json": models.LoanSearchBody,
    "alert_review.request.json": models.AlertReviewBody,
    "user_create.request.json": models.UserCreateBody,
    "user_update.request.json": models.UserUpdateBody,
}


def app(tunables: ApiTunables | None = None) -> FastAPI:
    """The app with only what building it reads: the bank and the access policy."""
    services = ApiServices(BankIdentity("HARBOR", "Harbor Bank"), AccessPolicy(), *([NOT_CALLED] * 7))
    return create_app(services, tunables or ApiTunables())


def routes(built: FastAPI) -> dict[tuple[str, str], APIRoute]:
    """Every route of the app by method and path template."""
    found: dict[tuple[str, str], APIRoute] = {}
    for route in built.routes:
        if isinstance(route, APIRoute):
            for method in route.methods or ():
                found[(method, route.path)] = route
    return found


def test_the_app_serves_exactly_the_routes_and_methods_of_the_contract() -> None:
    declared = {(operation.method, operation.template) for operation in operations()}
    assert set(routes(app())) == declared


def test_every_route_has_the_operation_id_and_exactly_the_status_codes_of_the_contract() -> None:
    served = routes(app())
    for operation in operations():
        route = served[(operation.method, operation.template)]
        statuses = {route.status_code or 200, *(int(status) for status in route.responses)}
        assert route.operation_id == operation.operation_id
        assert statuses == operation.statuses, operation.operation_id
        assert route.tags == [operation.tag]


def test_the_x_roles_of_every_operation_equal_the_access_policy() -> None:
    policy = AccessPolicy()
    for operation in operations():
        served_by = [op for op in Operation if policy.route(op).operation_id == operation.operation_id]
        assert served_by, operation.operation_id
        assert {(policy.route(op).method, policy.route(op).template) for op in served_by} == {
            (operation.method, operation.template)
        }
        if operation.roles == {"PUBLIC"}:
            assert all(policy.is_public(op) for op in served_by)
            continue
        roles = {role.value for op in served_by for role in policy.roles(op)}
        assert roles == set(operation.roles), operation.operation_id


def test_the_generated_documents_are_not_served_unless_exposed() -> None:
    assert not {path for _, path in routes(app())} & {"/docs", "/openapi.json", "/redoc"}
    exposed = {getattr(route, "path", "") for route in app(ApiTunables(expose_api_docs=True)).routes}
    assert {"/docs", "/openapi.json"} <= exposed


@pytest.mark.parametrize("name", sorted(EXAMPLE_REQUESTS))
def test_every_request_example_is_accepted_by_the_strict_request_model(name: str) -> None:
    document = json.loads((CONTRACTS / "examples" / "bank_agent" / name).read_text(encoding="utf-8"))
    EXAMPLE_REQUESTS[name].model_validate(document)


def _bank_examples() -> list[dict[str, str]]:
    index = json.loads((CONTRACTS / "examples" / "index.json").read_text(encoding="utf-8"))
    return [entry for entry in index["examples"] if entry["contract"] == "bank_agent.yaml"]


@pytest.mark.parametrize("entry", _bank_examples(), ids=lambda entry: entry["file"])
def test_every_example_of_the_bank_agent_contract_validates_against_its_schema(entry: dict[str, str]) -> None:
    document = json.loads((CONTRACTS / "examples" / entry["file"]).read_text(encoding="utf-8"))
    assert schemas().component_errors(entry["schema"], document) == []


def test_every_request_example_of_the_contract_has_a_request_model() -> None:
    index = json.loads((CONTRACTS / "examples" / "index.json").read_text(encoding="utf-8"))
    requests = {
        entry["file"].removeprefix("bank_agent/")
        for entry in index["examples"]
        if entry["file"].startswith("bank_agent/") and ".request." in entry["file"]
    }
    assert requests == set(EXAMPLE_REQUESTS)
