"""`env init`, `db up|migrate|reset`, `seed` and `stack up|down|status|env` (SPEC 20.1, 2.3)."""

from __future__ import annotations

import argparse
import shlex
from pathlib import Path

from onepledge_evaluation.dataset import DataSet
from onepledge_evaluation.errors import StackRunningError
from onepledge_evaluation.interface.composition import Harness
from onepledge_evaluation.interface.output import Console, Json
from onepledge_evaluation.runtime.env_file import EnvInit


def env_init(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """Write `.env` from `.env.example` unless it exists (or `--force`)."""
    result = EnvInit(harness.paths.root).run(force=arguments.force)
    if result.written:
        console.line(f"env: wrote .env with {result.filled} fresh or derived values (mode 0600)")
    else:
        console.line("env: .env already exists and was not changed (FORCE=1 replaces it)")
    console.result({"path": ".env", "written": result.written, "filled": result.filled})
    return 0


def _refuse_running(harness: Harness, action: str) -> None:
    running = [line.name for line in harness.stack.status() if line.pid is not None]
    if running:
        raise StackRunningError(
            f"The stack is running ({', '.join(running)}); run make down before {action}."
        )


def db(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """Provision, migrate or reset the four databases of the stack."""
    action: str = arguments.db_action
    if action == "up":
        harness.provisioner.provision()
    elif action == "migrate":
        harness.provisioner.migrate()
    else:
        _refuse_running(harness, "db-reset")
        harness.provisioner.reset()
    databases: list[Json] = [database.name for database in harness.config.databases()]
    console.line(f"db: {action} done for {len(databases)} databases of prefix {harness.config.prefix}")
    console.result({"action": action, "databases": databases})
    return 0


def seed(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """Load a data set into outside records and the three banks."""
    directory: Path = arguments.data_dir
    harness.seeder.seed(DataSet(directory))
    console.line(f"seed: done from {directory}")
    console.result({"data_dir": str(directory)})
    return 0


def stack(arguments: argparse.Namespace, harness: Harness, console: Console) -> int:
    """`stack up`, `down`, `status` or `env SERVICE`."""
    action: str = arguments.stack_action
    if action == "env":
        return _stack_env(arguments.service, harness, console)
    if action == "up":
        harness.provisioner.check_server()
        started = harness.stack.up()
        console.line(f"up: {started} started, every service answers")
        console.result({"started": started})
        return 0
    if action == "down":
        stopped = harness.stack.down()
        console.line(f"down: {stopped} stopped, no service of the stack is running")
        console.result({"stopped": stopped})
        return 0
    return _status(harness, console)


def _status(harness: Harness, console: Console) -> int:
    lines = harness.stack.status()
    rows = [
        (line.name, "-" if line.pid is None else str(line.pid), str(line.port), "up" if line.up else "down")
        for line in lines
    ]
    console.line(
        f"OnePledge layer 1 stack, prefix {harness.config.prefix}, port base {harness.config.port_base}"
    )
    console.table(("Service", "PID", "Port", "State"), rows)
    up = sum(1 for line in lines if line.up)
    console.line(f"{up} of {len(lines)} services up")
    services: list[Json] = [
        {"service": line.name, "pid": line.pid, "port": line.port, "up": line.up} for line in lines
    ]
    console.result({"services": services, "up": up})
    return 0


def _stack_env(service: str, harness: Harness, console: Console) -> int:
    environment = {definition.name: definition.environment for definition in harness.catalog.definitions()}[
        service
    ]
    for name, value in environment.items():
        console.shell_line(f"export {name}={shlex.quote(value)}")
    document: dict[str, Json] = dict(environment.items())
    console.result({"service": service, "environment": document})
    return 0
