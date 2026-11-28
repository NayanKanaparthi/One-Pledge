"""The composition root of the harness: one object that builds every collaborator from `.env`."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import cached_property
from pathlib import Path

from onepledge_evaluation.http_client import BoundedHttp
from onepledge_evaluation.runtime.env_file import load
from onepledge_evaluation.runtime.environments import ProcessEnvironments
from onepledge_evaluation.runtime.health import HealthProbe, HealthWaiter
from onepledge_evaluation.runtime.local_stack import LocalStack
from onepledge_evaluation.runtime.paths import WorkPaths
from onepledge_evaluation.runtime.provisioner import Provisioner
from onepledge_evaluation.runtime.seeder import Seeder
from onepledge_evaluation.runtime.services import ServiceCatalog
from onepledge_evaluation.runtime.stack_config import StackConfig
from onepledge_evaluation.settings import running_environment

type Report = Callable[[str], None]
BULK_RESPONSE_BYTES = 256 * 1024 * 1024
BULK_DEADLINE_SECONDS = 300.0


class Harness:
    """Builds the configuration, the stack, the provisioner and the clients of one working directory."""

    def __init__(self, root: Path, environ: Mapping[str, str], report: Report) -> None:
        self.paths = WorkPaths(root)
        self._environ = dict(environ)
        self.report = report

    @cached_property
    def config(self) -> StackConfig:
        """The stack configuration from `.env`, each variable overridden by the process environment."""
        return StackConfig.from_values(load(self.paths.root, self._environ))

    @cached_property
    def running(self) -> dict[str, str]:
        """The variables every child process needs to run, from the caller's environment."""
        return running_environment(self._environ)

    @cached_property
    def environments(self) -> ProcessEnvironments:
        """The environment of each process of the stack."""
        return ProcessEnvironments(self.config)

    @cached_property
    def catalog(self) -> ServiceCatalog:
        """The seven service definitions."""
        return ServiceCatalog(self.config)

    @cached_property
    def http(self) -> BoundedHttp:
        """The bounded HTTP client shared by the health probe, the replay and the scorecard."""
        return BoundedHttp()

    @cached_property
    def bulk_http(self) -> BoundedHttp:
        """A client for the doubles' test controls, whose `received` answers hold every request body."""
        return BoundedHttp(max_bytes=BULK_RESPONSE_BYTES, deadline=BULK_DEADLINE_SECONDS)

    @cached_property
    def stack(self) -> LocalStack:
        """The local stack launcher."""
        waiter = HealthWaiter(HealthProbe(self.http))
        return LocalStack(self.catalog.definitions(), self.paths, waiter, self.running, self.report)

    @cached_property
    def provisioner(self) -> Provisioner:
        """Provisioning, migrations and the fresh start."""
        return Provisioner(self.config, self.environments, self.running, self.report)

    @cached_property
    def seeder(self) -> Seeder:
        """Loading a data set into the databases."""
        return Seeder(self.config, self.environments, self.running, self.report)

    def close(self) -> None:
        """Release the HTTP connections, if any were opened."""
        for name in ("http", "bulk_http"):
            client = self.__dict__.get(name)
            if isinstance(client, BoundedHttp):
                client.close()
