"""The auditor's key is one row of `api_credentials` (SPEC_DECISIONS 27).

`principal` says whose key a row is: `MEMBER` (with its `member_id`) or `AUDITOR` (with none). A
key hash stays unique across both, so one key is one principal, and at most one auditor key is
active. Existing rows are members' keys. The access log records any row's `credential_id`.

Revision ID: 0005_auditor_credential
Revises: 0004_submission_counts
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_auditor_credential"
down_revision = "0004_submission_counts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add `principal`, let an auditor row have no member, and allow one active auditor key."""
    op.add_column(
        "api_credentials", sa.Column("principal", sa.Text(), nullable=False, server_default="MEMBER")
    )
    op.alter_column("api_credentials", "principal", server_default=None)
    op.alter_column("api_credentials", "member_id", nullable=True)
    op.create_check_constraint(
        "ck_api_credentials_principal", "api_credentials", "principal IN ('MEMBER', 'AUDITOR')"
    )
    op.create_check_constraint(
        "ck_api_credentials_member", "api_credentials", "(principal = 'MEMBER') = (member_id IS NOT NULL)"
    )
    op.create_index(
        "uq_api_credentials_active_auditor",
        "api_credentials",
        ["principal"],
        unique=True,
        postgresql_where=sa.text("principal = 'AUDITOR' AND active"),
    )


def downgrade() -> None:
    """Remove the auditor's rows and the column."""
    op.drop_index("uq_api_credentials_active_auditor", table_name="api_credentials")
    op.execute("DELETE FROM api_credentials WHERE principal = 'AUDITOR'")
    op.drop_constraint("ck_api_credentials_member", "api_credentials")
    op.drop_constraint("ck_api_credentials_principal", "api_credentials")
    op.alter_column("api_credentials", "member_id", nullable=False)
    op.drop_column("api_credentials", "principal")
