"""`seed`: outside records data and clients, each bank's reference data and the demo users (SPEC 20.2).

Every step is a service's own command run with the environment of that one database: `onepledge-
outside seed` and `clients add` (one client per bank, its key read from a variable the command is
given), `onepledge-bank seed-reference` per bank, and `onepledge-bank users create` for each demo
user of `reference.json` that the bank does not have yet, with `DEMO_USER_PASSWORD`. Each command is
idempotent, so `seed` is too.
"""

from __future__ import annotations

import json

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.errors import CommandFailedError
from onepledge_evaluation.runtime import programs
from onepledge_evaluation.runtime.environments import Environment, ProcessEnvironments
from onepledge_evaluation.runtime.provisioner import BANK_PROGRAM, OUTSIDE_PROGRAM, Report
from onepledge_evaluation.runtime.stack_config import StackConfig
from onepledge_evaluation.runtime.topology import BANKS, BankSite

CLIENT_KEY_VARIABLE = "OUTSIDE_CLIENT_KEY"
DEMO_LOGIN_VARIABLE = "DEMO_USER_PASSWORD"  # the variable `users create --password-env` reads


def client_name(bank: BankSite) -> str:
    """The outside records client of one bank: its launcher process name, for example `bank-harbor`."""
    return bank.service


class Seeder:
    """Loads a data set into the stack's databases through the services' own commands."""

    def __init__(
        self, config: StackConfig, environments: ProcessEnvironments, running: Environment, report: Report
    ) -> None:
        self._config = config
        self._environments = environments
        self._running = running
        self._report = report

    def _run(self, program: str, arguments: list[str], environment: Environment, step: str) -> str:
        result = programs.run(program, arguments, {**self._running, **environment})
        return programs.checked(result, step).stdout

    def seed(self, data: DataSet) -> None:
        """Outside records, its clients, reference data per bank, then the demo users."""
        data.require_complete()
        directory = str(data.directory)
        outside = self._environments.outside_admin()
        self._report(f"seed: outside records data of data set {data.directory.name}")
        self._run(OUTSIDE_PROGRAM, ["seed", "--data-dir", directory], outside, "onepledge-outside seed")
        for bank in BANKS:
            self._report(f"seed: outside records client {client_name(bank)}")
            key = self._config.bank_secret(bank, "OUTSIDE_API_KEY")
            arguments = ["clients", "add", "--name", client_name(bank), "--key-env", CLIENT_KEY_VARIABLE]
            self._run(OUTSIDE_PROGRAM, arguments, {**outside, CLIENT_KEY_VARIABLE: key}, "clients add")
        for bank in BANKS:
            self._report(f"seed: reference data of {bank.code}")
            arguments = ["seed-reference", "--data-dir", directory]
            self._run(BANK_PROGRAM, arguments, self._environments.bank_admin(bank), "seed-reference")
        reference = data.reference()
        for bank in BANKS:
            users = [user for user in reference.demo_users if user.bank_code == bank.code]
            existing = self._emails(bank)
            missing = [user for user in users if user.email.lower() not in existing]
            self._report(
                f"seed: demo users of {bank.code} ({len(missing)} to create, {len(existing)} present)"
            )
            for user in missing:
                arguments = ["users", "create", "--email", user.email, "--name", user.display_name]
                arguments += ["--role", user.role, "--password-env", DEMO_LOGIN_VARIABLE]
                self._run(BANK_PROGRAM, arguments, self._environments.bank_users(bank), "users create")

    def _emails(self, bank: BankSite) -> set[str]:
        out = self._run(
            BANK_PROGRAM,
            ["users", "list", "--json", "--quiet"],
            self._environments.bank_users(bank),
            "users list",
        )
        try:
            document = json.loads(out)
            return {str(item["email"]).lower() for item in document["items"]}
        except (ValueError, KeyError, TypeError):
            raise CommandFailedError(
                "onepledge-bank users list printed a document of another form."
            ) from None
