"""The parsers of `serve`, `users` and the read commands (`tapes`, `loans`, `lineage`, `alerts`, `audit`).

Every value is checked by the parser by the product's own rules, and a refusal never repeats it: an id
must be a canonical UUID (SPEC_DECISIONS 75), a number follows the one integer rule (SPEC_DECISIONS 37),
an audit action is an upper snake case code, and `--password-env` names a variable, never a password.
"""

from __future__ import annotations

import argparse
import re
import uuid

from onepledge_bank_agent.application.read_models import MAX_LIMIT
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import InvalidValueError
from onepledge_bank_agent.domain.text_rules import parse_integer
from onepledge_bank_agent.interface.cli.parser import ProductParser
from onepledge_bank_agent.interface.http.query import CANONICAL_UUID, CODE, MAX_CODE_LENGTH, MAX_SEQ

VARIABLE_NAME = re.compile(r"^[A-Z_][A-Z0-9_]{0,63}$")
DEFAULT_AUDIT_LIMIT = 50


def identifier(text: str) -> uuid.UUID:
    """A canonical UUID (36 lower case characters with hyphens)."""
    if not CANONICAL_UUID.fullmatch(text):
        raise argparse.ArgumentTypeError("must be a UUID in its 36 character lower case form")
    return uuid.UUID(text)


def _bounded(text: str, low: int, high: int) -> int:
    try:
        return parse_integer(text, "value", low, high)
    except InvalidValueError:
        raise argparse.ArgumentTypeError(f"must be a whole number from {low:,} to {high:,}") from None


def sequence_number(text: str) -> int:
    """`--after-seq`: 0 or more."""
    return _bounded(text, 0, MAX_SEQ)


def page_size(text: str) -> int:
    """`--limit`: 1 to 200."""
    return _bounded(text, 1, MAX_LIMIT)


def action_code(text: str) -> str:
    """`--action`: an audit action such as TAPE_UPLOADED."""
    if len(text) > MAX_CODE_LENGTH or not CODE.fullmatch(text):
        raise argparse.ArgumentTypeError("must be an audit action in upper case such as TAPE_UPLOADED")
    return text


def variable_name(text: str) -> str:
    """`--password-env`: the name of an environment variable."""
    if not VARIABLE_NAME.fullmatch(text):
        raise argparse.ArgumentTypeError("must be the name of an environment variable such as DEMO_PASSWORD")
    return text


def _full(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--full", action="store_true", help="show hashes in full instead of 12 characters")


def _users(commands: argparse._SubParsersAction[ProductParser]) -> list[argparse.ArgumentParser]:
    users = commands.add_parser(
        "users", help="create or list the people who sign in to the API", description="User administration."
    )
    actions = users.add_subparsers(dest="users_command", required=True, metavar="ACTION")
    create = actions.add_parser(
        "create",
        help="add an active user, with the password read from an environment variable",
        description="Add an active user as the app role (DATABASE_URL). The password is read from the "
        "variable VAR, 12 to 256 characters, and stored only as an Argon2id hash. Audited as USER_CREATED "
        "with via cli.",
    )
    create.add_argument(
        "--email", required=True, metavar="E", help="the sign in email, such as olive@bank.example"
    )
    create.add_argument("--name", required=True, metavar="N", help="the display name, 1 to 100 characters")
    create.add_argument(
        "--role",
        required=True,
        choices=[role.value for role in Role],
        metavar="R",
        help="ANALYST, CREDIT_OFFICER or ADMIN",
    )
    create.add_argument(
        "--password-env",
        required=True,
        type=variable_name,
        metavar="VAR",
        help="the environment variable that holds the password",
    )
    listing = actions.add_parser(
        "list", help="list every user", description="Every user, oldest first. Never shows a password hash."
    )
    return [create, listing]


def _tapes(commands: argparse._SubParsersAction[ProductParser]) -> list[argparse.ArgumentParser]:
    tapes = commands.add_parser("tapes", help="show tape submissions", description="Tape submissions.")
    actions = tapes.add_subparsers(dest="tapes_command", required=True, metavar="ACTION")
    listing = actions.add_parser(
        "list", help="list every submission", description="Every submission, newest first, with its counts."
    )
    show = actions.add_parser(
        "show",
        help="show one submission, and with --items the outcome of each row",
        description="One submission: its facts, counts and stage history; --items adds each row's outcome.",
    )
    show.add_argument("submission_id", type=identifier, metavar="SUBMISSION_ID", help="the submission id")
    show.add_argument("--items", action="store_true", help="list the outcome of every row")
    show.add_argument("--rejected-only", action="store_true", help="with --items, only the rejected rows")
    return [listing, show]


def _loan_views(commands: argparse._SubParsersAction[ProductParser]) -> list[argparse.ArgumentParser]:
    loans = commands.add_parser("loans", help="show one loan", description="Loans of this bank.")
    show = loans.add_subparsers(dest="loans_command", required=True, metavar="ACTION").add_parser(
        "show", help="show one loan with its values", description="One loan with the bank's own values."
    )
    show.add_argument("loan_id", type=identifier, metavar="LOAN_ID", help="the loan id")
    lineage = commands.add_parser(
        "lineage", help="show where a loan's state came from", description="Lineage."
    )
    trace = lineage.add_subparsers(dest="lineage_command", required=True, metavar="ACTION").add_parser(
        "show",
        help="every tape, check, request, certificate, token, alert and audit entry of one loan",
        description="The lineage of one loan (SPEC 17.3) with the raw rows as sent. Audited as "
        "LINEAGE_VIEWED with via cli.",
    )
    trace.add_argument("loan_id", type=identifier, metavar="LOAN_ID", help="the loan id")
    return [show, trace]


def _oversight(commands: argparse._SubParsersAction[ProductParser]) -> list[argparse.ArgumentParser]:
    alerts = commands.add_parser("alerts", help="show double pledge alerts", description="Alerts.")
    listing = alerts.add_subparsers(dest="alerts_command", required=True, metavar="ACTION").add_parser(
        "list", help="list every alert", description="Every alert, newest first."
    )
    audit = commands.add_parser("audit", help="show the audit log", description="The bank audit log.")
    show = audit.add_subparsers(dest="audit_command", required=True, metavar="ACTION").add_parser(
        "show",
        help="show audit entries in seq order",
        description="Audit entries after --after-seq, in seq order. Audited as AUDIT_LOG_VIEWED "
        "with via cli.",
    )
    show.add_argument("--after-seq", type=sequence_number, default=0, metavar="N", help="entries after seq N")
    show.add_argument(
        "--limit",
        type=page_size,
        default=DEFAULT_AUDIT_LIMIT,
        metavar="N",
        help="at most N entries, 1 to 200 (default 50)",
    )
    show.add_argument("--action", type=action_code, metavar="A", help="only entries of this action")
    return [listing, show]


def add_api_parsers(commands: argparse._SubParsersAction[ProductParser]) -> list[argparse.ArgumentParser]:
    """Add the parsers; returns every leaf parser, for the common flags."""
    serve = commands.add_parser(
        "serve",
        help="serve this bank's HTTP API, with the pipeline worker in a thread",
        description="Serve the API of contracts/bank_agent.yaml on BIND_HOST and PORT as the app role "
        "(DATABASE_URL), signing tokens with JWT_SECRET; the pipeline worker runs in a thread unless "
        "PIPELINE_WORKER_ENABLED is false. Logs go to stdout. Stops on SIGTERM or SIGINT.",
    )
    users = _users(commands)
    tapes = _tapes(commands)
    loan_views = _loan_views(commands)
    oversight = _oversight(commands)
    for parser in (*tapes, *loan_views, *oversight):
        _full(parser)
    return [serve, *users, *tapes, *loan_views, *oversight]
