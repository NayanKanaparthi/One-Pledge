"""A login attempt that the rate limit refused is told apart from a failed one (SPEC_DECISIONS 140).

SPEC 16.2 records every attempt in `login_attempts` and counts failed ones for the rate limit. An
attempt refused by the limit never reached the password, and counting it as a failure would keep
the limit on for a client that waits out its `Retry-After`. `rate_limited` marks such a row; a row
is never both a success and a refusal. Existing rows are failures or successes (false).

Revision ID: 0017_login_outcome
Revises: 0016_collate_c
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017_login_outcome"
down_revision = "0016_collate_c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add `rate_limited` and its check."""
    op.add_column(
        "login_attempts",
        sa.Column("rate_limited", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_check_constraint(
        "ck_login_attempts_outcome", "login_attempts", "NOT (succeeded AND rate_limited)"
    )


def downgrade() -> None:
    """Drop them."""
    op.drop_constraint("ck_login_attempts_outcome", "login_attempts", type_="check")
    op.drop_column("login_attempts", "rate_limited")
