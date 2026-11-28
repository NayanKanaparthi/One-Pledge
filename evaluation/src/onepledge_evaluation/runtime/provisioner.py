"""Provisioning, migrating and resetting the four databases of the stack (SPEC 2.3, 20.2).

`Provisioner` runs each service's own administrative commands (`onepledge-bank db provision`,
`onepledge-outside db migrate`, and so on), each with the administrative environment of that one
database, so the roles, grants and migrations are exactly those the services define. Every step
is one line. `reset` drops only the four databases and eight roles of this stack's prefix first.
"""

from __future__ import annotations

from collections.abc import Callable

from onepledge_evaluation.runtime import programs
from onepledge_evaluation.runtime.environments import Environment, ProcessEnvironments
from onepledge_evaluation.runtime.postgres import PostgresServer
from onepledge_evaluation.runtime.stack_config import StackConfig
from onepledge_evaluation.runtime.topology import BANKS, OUTSIDE_RECORDS

type Report = Callable[[str], None]
BANK_PROGRAM = "onepledge-bank"
OUTSIDE_PROGRAM = "onepledge-outside"


class Provisioner:
    """Creates, migrates and drops the stack's databases through the services' own commands."""

    def __init__(
        self, config: StackConfig, environments: ProcessEnvironments, running: Environment, report: Report
    ) -> None:
        self._config = config
        self._environments = environments
        self._running = running
        self._report = report
        self._server = PostgresServer(config.admin_url.reveal())

    def _targets(self) -> list[tuple[str, str, str, Environment]]:
        """(service, program, database, administrative environment) for the four databases."""
        targets = [
            (
                bank.service,
                BANK_PROGRAM,
                self._config.bank_database(bank).name,
                self._environments.bank_admin(bank),
            )
            for bank in BANKS
        ]
        outside = self._config.outside_database().name
        targets.append((OUTSIDE_RECORDS, OUTSIDE_PROGRAM, outside, self._environments.outside_admin()))
        return targets

    def _each(self, target: str, command: str, verb: str) -> None:
        self._server.check()
        for service, program, database, environment in self._targets():
            self._report(f"{target}: {verb} {database} ({service})")
            result = programs.run(program, ["db", command], {**self._running, **environment})
            programs.checked(result, f"{program} db {command} for {service}")

    def provision(self) -> None:
        """Create the roles and databases of the stack; already present ones are left as they are."""
        self._each("db-up", "provision", "provisioning")

    def migrate(self, target: str = "migrate") -> None:
        """Bring every database to the head revision as its owner role."""
        self._each(target, "migrate", "migrating")

    def reset(self, target: str = "db-reset") -> None:
        """Drop the stack's four databases and eight roles, then provision and migrate them again."""
        self._server.check()
        databases = self._config.databases()
        self._report(f"{target}: dropping the databases and roles of prefix {self._config.prefix}")
        dropped = self._server.drop(databases)
        self._report(f"{target}: dropped {dropped} of {len(databases) * 3} databases and roles")
        self._each(target, "provision", "provisioning")
        self._each(target, "migrate", "migrating")

    def check_server(self) -> None:
        """Raise a one sentence error unless PostgreSQL answers as a superuser."""
        self._server.check()
