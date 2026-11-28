"""`onepledge-bank users create` and `users list` (SPEC 16.1, 19).

Both run as the app role with the runtime settings and call the same use cases as `POST /v1/users` and
`GET /v1/users`. The password is read from the variable `--password-env` names, by the rules of every
setting, and is never printed, logged or audited; creation is audited as `USER_CREATED` with the system
actor and `{"via": "cli"}`.
"""

from __future__ import annotations

import argparse

from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.application.users import CreateUserCommand
from onepledge_bank_agent.domain.enums import Role
from onepledge_bank_agent.domain.errors import InvalidValueError
from onepledge_bank_agent.domain.integrity import render_time
from onepledge_bank_agent.domain.users import UserProfile
from onepledge_bank_agent.infrastructure.operator_errors import OperatorError
from onepledge_bank_agent.infrastructure.security.password_hasher import Argon2PasswordHasher
from onepledge_bank_agent.infrastructure.settings import missing, read_password
from onepledge_bank_agent.interface.cli.output import Output
from onepledge_bank_agent.interface.cli.pages import every_item
from onepledge_bank_agent.interface.composition import RuntimeComposition
from onepledge_bank_agent.interface.http import documents

INVALID_USER = "USER_INVALID"


def _refusal(error: InvalidValueError, variable: str) -> OperatorError:
    """The sentence for a value the user rules refuse; it names the argument, never the value."""
    field = error.details[0].field if error.details else ""
    sentences = {
        "password": f"The password in {variable} must be 12 to 256 characters long.",
        "email": "The --email value must be an address such as olive@bank.example, at most 254 characters.",
        "display_name": "The --name value must be 1 to 100 characters with no control character.",
    }
    return OperatorError(sentences.get(field, "The user is not valid."), INVALID_USER)


def users_create(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Add one active user."""
    variable = arguments.password_env
    password = read_password(variable)
    if password is None:
        raise missing(variable)
    try:
        profile = UserProfile(arguments.email, arguments.name, Role(arguments.role))
        command = CreateUserCommand(profile, password.get_secret_value(), Requester.command_line())
        user = composition.user_services(Argon2PasswordHasher()).create.execute(command)
    except InvalidValueError as error:
        raise _refusal(error, variable) from None
    if output.as_json:
        output.success({"user": documents.user(user)})
        return 0
    output.line(f"Created {user.role.value} user {user.display_name} <{user.email}> with id {user.user_id}.")
    return 0


def users_list(arguments: argparse.Namespace, composition: RuntimeComposition, output: Output) -> int:
    """Every user, oldest first."""
    users = every_item(composition.user_services(Argon2PasswordHasher()).page.execute)
    if output.as_json:
        output.success({"items": [documents.user(user) for user in users], "total": len(users)})
        return 0
    rows = [
        (
            output.identifier(str(user.user_id)),
            user.email,
            user.display_name,
            user.role.value,
            "yes" if user.active else "no",
            render_time(user.created_at),
        )
        for user in users
    ]
    active = sum(1 for user in users if user.active)
    output.table(
        "Users",
        ("user", "email", "name", "role", "active", "created"),
        rows,
        ("user", "users"),
        f"{active:,} active.",
    )
    return 0
