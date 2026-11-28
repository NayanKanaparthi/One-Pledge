"""Dispatch of `serve`, `users` and the read commands (SPEC 19).

The read and user commands run as the app role with the runtime settings, after the same guarded
startup checks as the worker (reachable, UTF8, session parameters, schema at head, least-privilege
role); `serve` adds its own settings and bind checks (`serve.py`).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Mapping
from types import MappingProxyType

from onepledge_bank_agent.infrastructure.db.errors import database_errors_as_operator_errors
from onepledge_bank_agent.infrastructure.logging import configure_logging
from onepledge_bank_agent.infrastructure.settings import load_runtime_settings
from onepledge_bank_agent.interface.cli.loan_commands import lineage_show, loans_show
from onepledge_bank_agent.interface.cli.output import Output
from onepledge_bank_agent.interface.cli.read_commands import alerts_list, audit_show, tapes_list, tapes_show
from onepledge_bank_agent.interface.cli.serve import serve
from onepledge_bank_agent.interface.cli.startup import start_runtime
from onepledge_bank_agent.interface.cli.user_commands import users_create, users_list
from onepledge_bank_agent.interface.composition import RuntimeComposition
from onepledge_bank_agent.interface.resources import Collaborators

QUIET_LEVEL = "WARNING"
type ReadHandler = Callable[[argparse.Namespace, RuntimeComposition, Output], int]
HANDLERS: Mapping[tuple[str, str], ReadHandler] = MappingProxyType(
    {
        ("users", "create"): users_create,
        ("users", "list"): users_list,
        ("tapes", "list"): tapes_list,
        ("tapes", "show"): tapes_show,
        ("loans", "show"): loans_show,
        ("lineage", "show"): lineage_show,
        ("alerts", "list"): alerts_list,
        ("audit", "show"): audit_show,
    }
)
API_COMMANDS = frozenset({"serve", *(command for command, _ in HANDLERS)})


def run_api_command(
    arguments: argparse.Namespace, output: Output, collaborators: Collaborators | None
) -> int:
    """Run `serve` or one of the read and user commands; returns the exit code."""
    if arguments.command == "serve":
        return serve(arguments.quiet, collaborators)
    action = getattr(arguments, f"{arguments.command}_command")
    settings = load_runtime_settings()
    configure_logging(settings.bank_code, QUIET_LEVEL if arguments.quiet else settings.log_level, sys.stderr)
    with database_errors_as_operator_errors(), RuntimeComposition(settings, collaborators) as composition:
        start_runtime(composition)
        return HANDLERS[(arguments.command, action)](arguments, composition, output)
