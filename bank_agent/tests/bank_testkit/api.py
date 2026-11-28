"""The bank agent's HTTP API in process: the app `serve` builds, over a test database, in-process outside
records and the doubles, with one signed in user per role.

Users are created through the product's own `CreateUser` (Argon2id) and sign in through
`POST /v1/auth/login`, so every token a test sends was issued exactly as a console's would be.
"""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Self, TypedDict, Unpack

import httpx2
from fastapi.testclient import TestClient

from bank_testkit.data import seed_reference
from bank_testkit.database import BankDatabase, drop, new_bank_database, provision_and_migrate
from bank_testkit.doubles import InProcessDoubles
from bank_testkit.outside import OutsideService
from bank_testkit.pipeline import BankAgentHarness, Services
from onepledge_bank_agent.application.ports import Clock
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.users import CreateUserCommand
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.users import User, UserProfile
from onepledge_bank_agent.infrastructure.security.password_hasher import Argon2PasswordHasher
from onepledge_bank_agent.infrastructure.serve_settings import ServeSettings
from onepledge_bank_agent.interface.http.app import create_app
from onepledge_bank_agent.interface.services import ApiServices

JWT_SECRET_BYTES = 48


class RequestOptions(TypedDict, total=False):
    """What a test sends besides the method, the path and the role."""

    json: object
    data: dict[str, str]
    files: dict[str, tuple[str, bytes, str]]
    params: Mapping[str, str | int]
    headers: dict[str, str]
    content: bytes


def new_secret() -> str:
    """A token secret of this test run only (never a published vector)."""
    return secrets.token_urlsafe(JWT_SECRET_BYTES)


class ApiHarness:
    """One bank agent's API and the people who use it."""

    def __init__(
        self,
        database: BankDatabase,
        services: Services,
        *,
        clock: Clock | None = None,
        environment: Mapping[str, str] | None = None,
    ) -> None:
        extra = {"PORT": "8080", "JWT_SECRET": new_secret(), **(environment or {})}
        self.agent = BankAgentHarness(database, services, clock=clock, environment=extra)
        self.serve = ServeSettings.from_env(self.agent.environment)
        self.services: ApiServices = self.agent.composition.api_services(self.serve)
        self.app = create_app(self.services, self.serve.api)
        self.client = TestClient(self.app, raise_server_exceptions=False)
        self.passwords: dict[uuid.UUID, str] = {}
        self.users: dict[Role, User] = {role: self.add_user(role) for role in Role}
        self.tokens: dict[Role, str] = {role: self.sign_in(self.users[role]) for role in Role}

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self.client.close()
        self.agent.__exit__(kind, error, trace)

    def add_user(self, role: Role, email: str | None = None) -> User:
        """A user created by the product's own use case, with a fresh password."""
        password = secrets.token_urlsafe(18)
        address = email or f"{role.value.lower()}-{uuid.uuid4().hex[:8]}@harbor.example"
        profile = UserProfile(address, f"Test {role.value.title().replace('_', ' ')}", role)
        create = self.agent.composition.user_services(Argon2PasswordHasher()).create
        user = create.execute(CreateUserCommand(profile, password, Requester.command_line()))
        self.passwords[user.user_id] = password
        return user

    def login(self, email: str, password: str, **headers: str) -> httpx2.Response:
        """`POST /v1/auth/login`."""
        return self.client.post(
            "/v1/auth/login", json={"email": email, "password": password}, headers=headers
        )

    def sign_in(self, user: User) -> str:
        """A fresh access token of a user this harness created."""
        response = self.login(user.email, self.passwords[user.user_id])
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        assert isinstance(token, str)
        return token

    def refresh(self) -> None:
        """Sign every role's user in again (after a test moved the clock past their tokens)."""
        self.tokens = {role: self.sign_in(user) for role, user in self.users.items()}

    def headers(self, role: Role | None) -> dict[str, str]:
        """The bearer header of a role's user (none for None)."""
        return {"Authorization": f"Bearer {self.tokens[role]}"} if role is not None else {}

    def call(
        self, method: str, path: str, role: Role | None, **options: Unpack[RequestOptions]
    ) -> httpx2.Response:
        """One request as the user of `role` (no token for None)."""
        sent: RequestOptions = {**options, "headers": {**self.headers(role), **options.get("headers", {})}}
        return self.client.request(method, path, **sent)


@contextmanager
def served_bank(
    data: Path,
    outside: OutsideService,
    *,
    clock: Clock | None = None,
    environment: Mapping[str, str] | None = None,
) -> Iterator[ApiHarness]:
    """A fresh migrated database seeded with one bank's reference data, fresh doubles, and the API over
    them; everything is dropped afterwards."""
    variables = {"BANK_CODE": "HARBOR", **(environment or {})}
    bank_code = variables["BANK_CODE"]
    database = new_bank_database(bank_code.lower())
    provision_and_migrate(database)
    doubles = InProcessDoubles()
    try:
        seed_reference(database, data, bank_code)
        with ApiHarness(database, Services(outside, doubles), clock=clock, environment=variables) as api:
            yield api
    finally:
        doubles.close()
        drop(database)


def upload(
    api: ApiHarness, role: Role | None, fields: Mapping[str, str], content: bytes, name: str = "tape.csv"
) -> httpx2.Response:
    """`POST /v1/tapes` as a multipart form."""
    return api.call("POST", "/v1/tapes", role, data=dict(fields), files={"file": (name, content, "text/csv")})
