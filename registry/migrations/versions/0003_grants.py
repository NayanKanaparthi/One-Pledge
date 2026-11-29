"""The app role's privileges: read, append and count, never rewrite the ledger (SPEC 5).

The app role is `{database}_app`, the role `db provision` creates, and the role `serve` uses.
It may read and append `ledger_events` and nothing else there: no UPDATE, no DELETE, no
TRUNCATE. It reads `members` and `api_credentials` and cannot change them (`db migrate`, as the
owner, writes them). Each other table gets exactly what SPEC 5.2 says the service does with it:
locks are acquired and released, cases opened and resolved, outbox messages acknowledged, the
access log appended. No table gives the app role DELETE or TRUNCATE.

Revision ID: 0003_grants
Revises: 0002_ledger_guard
"""

from __future__ import annotations

import re

from alembic import op
from alembic.util import CommandError
from sqlalchemy import text

revision = "0003_grants"
down_revision = "0002_ledger_guard"
branch_labels = None
depends_on = None

GRANTS = {
    "ledger_events": ("SELECT", "INSERT"),
    "members": ("SELECT",),
    "api_credentials": ("SELECT",),
    "submissions": ("SELECT", "INSERT"),
    "pledge_locks": ("SELECT", "INSERT", "UPDATE"),
    "lock_field_tokens": ("SELECT", "INSERT"),
    "match_candidates": ("SELECT", "INSERT"),
    "conflict_cases": ("SELECT", "INSERT", "UPDATE"),
    "certificates": ("SELECT", "INSERT"),
    "checkpoints": ("SELECT", "INSERT"),
    "outbox": ("SELECT", "INSERT", "UPDATE"),
    "access_log": ("INSERT",),
}
_ROLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def app_role() -> str:
    """`{database}_app`, which must exist."""
    bind = op.get_bind()
    role = str(bind.execute(text("SELECT current_database() || '_app'")).scalar_one())
    found = bind.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role}).first()
    if not _ROLE_NAME.fullmatch(role) or found is None:
        raise CommandError("The app role {database}_app does not exist; run db provision first.")
    return role


def upgrade() -> None:
    """Grant exactly the privileges of GRANTS."""
    role = app_role()
    for table, privileges in GRANTS.items():
        op.execute(f'GRANT {", ".join(privileges)} ON TABLE {table} TO "{role}"')


def downgrade() -> None:
    """Revoke every privilege of the app role on the registry tables."""
    role = app_role()
    for table in GRANTS:
        op.execute(f'REVOKE ALL ON TABLE {table} FROM "{role}"')
