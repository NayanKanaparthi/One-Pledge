"""`GET /healthz` in process: the contract's `Health` schema, no redirect, no documentation routes."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import AbstractContextManager
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import structlog
import yaml
from fastapi import FastAPI
from jsonschema import Draft202012Validator
from onepledge_registry.application.authenticate_member import AuthenticateMember
from onepledge_registry.application.deliver_outbox import DeliverOutbox
from onepledge_registry.application.fetch_certificate import FetchCertificate
from onepledge_registry.application.fetch_latest_checkpoint import FetchLatestCheckpoint
from onepledge_registry.application.issue_certificate import IssueCertificate
from onepledge_registry.application.open_case import OpenCase
from onepledge_registry.application.ports import SubmissionTransaction
from onepledge_registry.application.release_locks import ReleaseLocks
from onepledge_registry.application.sign_checkpoint import SignCheckpoint
from onepledge_registry.application.submit_batch import DecisionSteps, SubmissionPolicy, SubmitBatch
from onepledge_registry.domain.certificate import SignedCertificate
from onepledge_registry.domain.checkpoint import SignedCheckpoint
from onepledge_registry.domain.outbox import PendingMessage
from onepledge_registry.infrastructure.signing import Ed25519Signer
from onepledge_registry.infrastructure.system import RandomIds, SystemClock
from onepledge_registry.interface.http import UseCases, create_app

pytestmark = [pytest.mark.unit, pytest.mark.contract]

REPOSITORY = Path(__file__).resolve().parents[2]
CONTRACT = REPOSITORY / "contracts" / "registry.yaml"


class NoDatabase:
    """Health reads no database: any call here fails the test."""

    def member_for(self, key_sha256: str) -> str | None:
        raise AssertionError(key_sha256)

    def begin(self) -> AbstractContextManager[SubmissionTransaction]:
        raise AssertionError

    def certificate(self, certificate_id: str) -> SignedCertificate | None:
        raise AssertionError(certificate_id)

    def latest_checkpoint(self) -> SignedCheckpoint | None:
        raise AssertionError

    def waiting(self, member_id: str, count: int) -> tuple[PendingMessage, ...]:
        raise AssertionError(member_id)

    def acknowledge(self, member_id: str, message_id: str, at: datetime) -> bool:
        raise AssertionError(message_id)


def health_app() -> FastAPI:
    signer, ids, store = Ed25519Signer(bytes(range(1, 33)), "registry-test-1"), RandomIds(), NoDatabase()
    steps = DecisionSteps(
        ReleaseLocks(ids), OpenCase(ids), IssueCertificate(signer), SignCheckpoint(signer, ids)
    )
    clock = SystemClock()
    submit = SubmitBatch(store, steps, SubmissionPolicy("1.1", 10), clock, ids)
    use_cases = UseCases(
        AuthenticateMember(store),
        submit,
        FetchCertificate(store),
        FetchLatestCheckpoint(store),
        DeliverOutbox(store, clock),
    )
    return create_app(use_cases, structlog.get_logger())


class InProcessApi:
    """Calls the ASGI app in-process through httpx (no network, no server)."""

    def __init__(self) -> None:
        self._runner = asyncio.Runner()
        transport = httpx.ASGITransport(app=health_app(), raise_app_exceptions=False)
        self._client = httpx.AsyncClient(transport=transport, base_url="http://testserver")

    def request(self, method: str, url: str) -> httpx.Response:
        """One request; the query string goes in `url`."""
        return self._runner.run(self._client.request(method, url))

    def close(self) -> None:
        """Close the client and the event loop."""
        self._runner.run(self._client.aclose())
        self._runner.close()


@pytest.fixture
def api() -> Iterator[InProcessApi]:
    client = InProcessApi()
    yield client
    client.close()


def health_schema() -> dict[str, Any]:
    document = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    schema: dict[str, Any] = document["components"]["schemas"]["Health"]
    return schema


def test_health_is_the_contract_schema_without_the_test_double_flag(api: InProcessApi) -> None:
    response = api.request("GET", "/healthz")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    body = response.json()
    Draft202012Validator(health_schema()).validate(body)
    assert body == {"status": "ok", "service": "registry"}
    assert set(body) <= set(health_schema()["properties"])


def test_health_ignores_a_query_string(api: InProcessApi) -> None:
    assert api.request("GET", "/healthz?probe=2").status_code == 200


@pytest.mark.parametrize("path", ["/healthz/", "/docs", "/redoc", "/openapi.json", "/v1/submissions/"])
def test_a_trailing_slash_or_documentation_path_is_not_found_never_a_redirect(
    api: InProcessApi, path: str
) -> None:
    response = api.request("GET", path)
    assert response.status_code == 404
    assert "location" not in response.headers
