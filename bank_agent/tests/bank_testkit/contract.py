"""`contracts/bank_agent.yaml` for the API tests: its operations, and the check of a live answer."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any

import httpx2
import yaml

from bank_testkit.data import CONTRACTS
from onepledge_contract_fakes.contracts_check.schemas import ContractSchemas

METHODS = ("get", "post", "put", "patch", "delete")


@dataclass(frozen=True)
class ContractOperation:
    """One operation of the YAML."""

    method: str
    template: str
    operation_id: str
    roles: frozenset[str]
    statuses: frozenset[int]
    tag: str


@cache
def bank_contract() -> dict[str, Any]:
    """The parsed YAML."""
    loaded: dict[str, Any] = yaml.safe_load((CONTRACTS / "bank_agent.yaml").read_text(encoding="utf-8"))
    return loaded


@cache
def schemas() -> ContractSchemas:
    """The validator of the YAML's schemas."""
    return ContractSchemas(bank_contract(), "bank_agent.yaml")


def operations() -> list[ContractOperation]:
    """Every operation, in the YAML's order."""
    found = []
    for template, item in bank_contract()["paths"].items():
        for method in METHODS:
            operation = item.get(method)
            if operation is None:
                continue
            found.append(
                ContractOperation(
                    method.upper(),
                    template,
                    operation["operationId"],
                    frozenset(operation.get("x-roles", ())),
                    frozenset(int(status) for status in operation["responses"]),
                    operation["tags"][0],
                )
            )
    return found


def operation(operation_id: str) -> ContractOperation:
    """The operation with this `operationId`."""
    return next(found for found in operations() if found.operation_id == operation_id)


def problems(operation_id: str, response: httpx2.Response) -> list[str]:
    """What is wrong with a live answer of an operation: an undeclared status, or a body the declared
    schema refuses."""
    declared = operation(operation_id)
    body = response.json() if response.content else None
    return schemas().response_errors(declared.template, declared.method, response.status_code, body)
