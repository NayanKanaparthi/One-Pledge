"""`submissions.kind` and `submissions.item_count`, which the daily item cap counts (SPEC_DECISIONS 23).

Both are facts of the stored `SubmissionResult`: its `kind` and the length of its `results`. The
cap is the sum of `item_count` over the member's BACK_BOOK and PLEDGE submissions of one UTC day,
so the index serves that sum. Two more indexes serve the decision: Rule C finds the active locks
of one BORROWER token, and a release finds the OPEN cases of one lock.

Revision ID: 0004_submission_counts
Revises: 0003_grants
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_submission_counts"
down_revision = "0003_grants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the two columns with their checks, and the three indexes."""
    op.add_column("submissions", sa.Column("kind", sa.Text(), nullable=False))
    op.add_column("submissions", sa.Column("item_count", sa.Integer(), nullable=False))
    op.create_check_constraint(
        "ck_submissions_kind", "submissions", "kind IN ('BACK_BOOK', 'PLEDGE', 'RELEASE')"
    )
    op.create_check_constraint("ck_submissions_item_count", "submissions", "item_count BETWEEN 1 AND 500")
    op.create_index("ix_submissions_member_received_at", "submissions", ["member_id", "received_at"])
    op.create_index("ix_lock_field_tokens_kind_token", "lock_field_tokens", ["token_kind", "token"])
    op.create_index("ix_conflict_cases_lock_id", "conflict_cases", ["lock_id"])


def downgrade() -> None:
    """Drop the indexes and the two columns."""
    op.drop_index("ix_conflict_cases_lock_id", table_name="conflict_cases")
    op.drop_index("ix_lock_field_tokens_kind_token", table_name="lock_field_tokens")
    op.drop_index("ix_submissions_member_received_at", table_name="submissions")
    op.drop_constraint("ck_submissions_item_count", "submissions")
    op.drop_constraint("ck_submissions_kind", "submissions")
    op.drop_column("submissions", "item_count")
    op.drop_column("submissions", "kind")
