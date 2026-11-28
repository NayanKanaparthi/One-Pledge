"""Settings of `onepledge-bank serve` (SPEC 3.3, 16.2, 18.1; SPEC_DECISIONS 73, 112.12).

The only settings that read `BIND_HOST` (an IPv4 or IPv6 literal; a name, `localhost` included,
is malformed), `PORT` (no default), `JWT_SECRET` and the tunables of the HTTP API. They hold the
runtime settings beside them and never an owner or superuser URL. Every value is checked when it
is read; what `serve` requires (every dependency, the secret) is checked by
`require_complete()` at its `settings` startup check, before anything is opened. Whether the
address belongs to this machine and the port is free is probed by `check_binding()`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, SecretStr

from onepledge_bank_agent.infrastructure.binding import BindProbe, check_binding, socket_probe
from onepledge_bank_agent.infrastructure.operator_errors import CONFIGURATION_ERROR, OperatorError
from onepledge_bank_agent.infrastructure.setting_reader import MAX_PORT, SettingReader, invalid
from onepledge_bank_agent.infrastructure.settings import (
    RuntimeSettings,
    missing,
    read_environment,
    refuse_shared_keys,
)

MIN_SECRET_BYTES = 32
MAX_TOKEN_TTL_SECONDS = 86_400
MAX_LOGIN_WINDOW_SECONDS = 86_400
MAX_LOGIN_FAILURES = 10_000
ORIGIN_RULE = "a comma separated list of origins such as https://console.example or http://127.0.0.1:3000"


def _origins(read: SettingReader) -> tuple[str, ...]:
    """`CORS_ALLOWED_ORIGINS`: each an http or https scheme and a host (and port), nothing more."""
    value = read.text("CORS_ALLOWED_ORIGINS")
    if value is None:
        return ()
    origins = []
    for part in value.split(","):
        origin = part.strip(" ")
        parts = urlsplit(origin)
        bare = not (parts.path or parts.query or parts.fragment or parts.username or parts.password)
        if parts.scheme not in ("http", "https") or not parts.hostname or not bare:
            raise invalid("CORS_ALLOWED_ORIGINS", ORIGIN_RULE)
        origins.append(origin)
    return tuple(origins)


def _jwt_secret(read: SettingReader) -> SecretStr | None:
    """`JWT_SECRET`, at least 32 bytes (SPEC 16.2); the sentence never shows the value."""
    secret = read.secret("JWT_SECRET")
    if secret is not None and len(secret.get_secret_value().encode("utf-8")) < MIN_SECRET_BYTES:
        raise OperatorError(
            "Configuration error: JWT_SECRET must be at least 32 bytes long.", CONFIGURATION_ERROR
        )
    return secret


class ApiTunables(BaseModel):
    """The tunables of the HTTP API (SPEC 3.3)."""

    model_config = ConfigDict(frozen=True)

    access_token_ttl_seconds: int = 900
    login_max_failures_per_email: int = 5
    login_max_failures_per_address: int = 20
    login_window_seconds: int = 900
    cors_allowed_origins: tuple[str, ...] = ()
    expose_api_docs: bool = False

    @classmethod
    def read(cls, read: SettingReader) -> Self:
        """Every API tunable, each with its default."""
        return cls(
            access_token_ttl_seconds=read.integer("ACCESS_TOKEN_TTL_SECONDS", 900, 60, MAX_TOKEN_TTL_SECONDS),
            login_max_failures_per_email=read.integer(
                "LOGIN_MAX_FAILURES_PER_EMAIL", 5, 1, MAX_LOGIN_FAILURES
            ),
            login_max_failures_per_address=read.integer(
                "LOGIN_MAX_FAILURES_PER_ADDRESS", 20, 1, MAX_LOGIN_FAILURES
            ),
            login_window_seconds=read.integer("LOGIN_WINDOW_SECONDS", 900, 1, MAX_LOGIN_WINDOW_SECONDS),
            cors_allowed_origins=_origins(read),
            expose_api_docs=read.boolean("EXPOSE_API_DOCS", False),
        )


class ServeSettings(BaseModel):
    """The runtime settings, the address to listen on, the token secret and the API tunables."""

    model_config = ConfigDict(frozen=True)

    runtime: RuntimeSettings
    bind_host: str
    port: int
    jwt_secret: SecretStr | None
    api: ApiTunables

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> Self:
        """The runtime variables, BIND_HOST (default 127.0.0.1), PORT (required), JWT_SECRET and the
        API tunables."""
        read = SettingReader(environ)
        runtime = RuntimeSettings.from_env(environ)
        if read.text("PORT") is None:
            raise missing("PORT")
        secret = _jwt_secret(read)
        refuse_shared_keys((*runtime.outbound_keys(), ("JWT_SECRET", secret)))
        return cls(
            runtime=runtime,
            bind_host=read.bind_host(),
            port=read.integer("PORT", 0, 1, MAX_PORT),
            jwt_secret=secret,
            api=ApiTunables.read(read),
        )

    def require_jwt_secret(self) -> str:
        """JWT_SECRET, the signing secret of this bank's tokens."""
        if self.jwt_secret is None:
            raise missing("JWT_SECRET")
        return self.jwt_secret.get_secret_value()

    def require_complete(self) -> None:
        """Every variable `serve` needs, each with its own sentence: the app role's database, the token
        secret, outside records, both key holders and the registry with its member id and keys."""
        runtime = self.runtime
        runtime.require_database_url()
        self.require_jwt_secret()
        runtime.require_outside_records()
        runtime.registry.require_key_holder(1)
        runtime.registry.require_key_holder(2)
        runtime.registry.require_registry()
        runtime.registry.require_member_id()
        runtime.registry.require_public_keys()

    def check_binding(self, probe: BindProbe = socket_probe) -> None:
        """The machine address probe of SPEC_DECISIONS 73 point 3, which `serve` runs before it opens
        anything: BIND_HOST must be an address of this machine and PORT free on it (`binding.py`)."""
        check_binding(self.bind_host, self.port, probe)


def load_serve_settings() -> ServeSettings:
    """`serve` settings from the process environment."""
    return ServeSettings.from_env(read_environment())
