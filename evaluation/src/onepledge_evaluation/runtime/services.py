"""The seven services of the local stack: program, port, environment and how to tell it is up (SPEC 20.2).

A service is up when its `/healthz` answers `status: ok` with the service name its contract gives
(`bank_agent`, `outside_records`, `key_holder`, `registry`), and, for a bank agent, its `/readyz`
answers 200 (the database is at the head revision).
"""

from __future__ import annotations

from dataclasses import dataclass

from onepledge_evaluation.runtime.environments import Environment, ProcessEnvironments
from onepledge_evaluation.runtime.stack_config import StackConfig
from onepledge_evaluation.runtime.topology import (
    BANKS,
    KEY_HOLDER_1,
    KEY_HOLDER_2,
    OUTSIDE_RECORDS,
    REGISTRY,
    SERVICE_ORDER,
)


@dataclass(frozen=True)
class ServiceDefinition:
    """One process of the stack."""

    name: str
    program: str
    port: int
    health_service: str
    needs_ready: bool
    environment: Environment

    @property
    def base_url(self) -> str:
        """The loopback base URL of the service."""
        return StackConfig.url_of(self.port)


class ServiceCatalog:
    """The service definitions of one stack, in start order."""

    def __init__(self, config: StackConfig) -> None:
        self._config = config
        self._environments = ProcessEnvironments(config)

    def definitions(self) -> tuple[ServiceDefinition, ...]:
        """Every service, in the order they start (the doubles and outside records first)."""
        config, environments = self._config, self._environments
        services = {
            REGISTRY: ServiceDefinition(
                REGISTRY,
                "onepledge-fake-registry",
                config.registry_port(),
                "registry",
                False,
                environments.registry(),
            ),
            OUTSIDE_RECORDS: ServiceDefinition(
                OUTSIDE_RECORDS,
                "onepledge-outside",
                config.outside_port(),
                "outside_records",
                False,
                environments.outside_serving(),
            ),
        }
        for holder in (KEY_HOLDER_1, KEY_HOLDER_2):
            services[holder] = ServiceDefinition(
                holder,
                "onepledge-fake-keyholder",
                config.key_holder_port(holder),
                "key_holder",
                False,
                environments.key_holder(holder),
            )
        for bank in BANKS:
            services[bank.service] = ServiceDefinition(
                bank.service,
                "onepledge-bank",
                config.bank_port(bank),
                "bank_agent",
                True,
                environments.bank_serving(bank),
            )
        return tuple(services[name] for name in SERVICE_ORDER)

    def get(self, name: str) -> ServiceDefinition | None:
        """The service with this launcher name, or None."""
        for service in self.definitions():
            if service.name == name:
                return service
        return None
