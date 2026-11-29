"""The registry tables of SPEC 5: `ledger_events` and the eleven projection tables.

`ledger_events` has exactly the columns of decision 5. Member and asset live inside `payload`,
which is the canonical JSON text of the event's payload, so the stored bytes are the hashed
bytes. `recorded_at` and every other time is a whole second, so the wire string inside a hash or
a signature comes back exactly. Every column of the projections is a field of `registry.yaml` or
of an event payload of the double. No table has a `facility_ref` (decision 4), a raw loan value,
an API key or a signing seed.

Revision ID: 0001_schema
Revises:
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_schema"
down_revision = None
branch_labels = None
depends_on = None

EVENT_TYPES = (
    "MEMBER_JOINED",
    "LOCK_ACQUIRED",
    "LOCK_RELEASED",
    "CONFLICT_DETECTED",
    "CASE_OPENED",
    "CASE_RESOLVED",
    "CERTIFICATE_ISSUED",
    "CHECKPOINT_SIGNED",
    "KEY_ROTATED",
)
FIELD_KINDS = ("VIN", "BORROWER", "AMOUNT_EXACT", "AMOUNT_100", "AMOUNT_1000", "DATE_DAY", "DATE_MONTH")
TOKEN_KINDS = ("ASSET", *FIELD_KINDS)
HEX = "~ '^[0-9a-f]{64}$'"
SIGNATURE = "~ '^[A-Za-z0-9+/]{86}==$'"
KEY_ID = "~ '^[a-z0-9-]{1,64}$'"
TABLES = (
    "access_log",
    "outbox",
    "checkpoints",
    "certificates",
    "conflict_cases",
    "match_candidates",
    "lock_field_tokens",
    "pledge_locks",
    "submissions",
    "api_credentials",
    "members",
    "ledger_events",
)


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _kinds_list(column: str) -> str:
    return f"{column} <@ ARRAY[{', '.join(repr(kind) for kind in TOKEN_KINDS)}]::text[]"


def _whole_second(table: str, column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        f"date_trunc('second', {column}) = {column}", name=f"ck_{table}_{column}_second"
    )


def _uuid(name: str, nullable: bool = False, primary_key: bool = False) -> sa.Column[Any]:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable, primary_key=primary_key)


def _hex(name: str, nullable: bool = False) -> sa.Column[Any]:
    return sa.Column(name, sa.CHAR(64), sa.CheckConstraint(f"{name} {HEX}"), nullable=nullable)


def _ledger() -> None:
    op.create_table(
        "ledger_events",
        sa.Column("seq", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        _hex("payload_hash"),
        _hex("prev_hash"),
        _hex("event_hash"),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("seq >= 1", name="ck_ledger_events_seq"),
        sa.CheckConstraint(_one_of("event_type", EVENT_TYPES), name="ck_ledger_events_event_type"),
        sa.CheckConstraint("payload IS JSON OBJECT WITH UNIQUE KEYS", name="ck_ledger_events_payload"),
        sa.CheckConstraint("schema_version = 1", name="ck_ledger_events_schema_version"),
        _whole_second("ledger_events", "recorded_at"),
        sa.UniqueConstraint("event_hash", name="uq_ledger_events_event_hash"),
    )


def _members() -> None:
    op.create_table(
        "members",
        _uuid("member_id", primary_key=True),
        sa.Column("joined_seq", sa.BigInteger(), nullable=False, unique=True),
    )
    op.create_table(
        "api_credentials",
        _uuid("credential_id", primary_key=True),
        _uuid("member_id"),
        _hex("key_sha256"),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("key_sha256", name="uq_api_credentials_key_sha256"),
    )


def _submissions_and_locks() -> None:
    op.create_table(
        "submissions",
        _uuid("submission_id", primary_key=True),
        _uuid("member_id"),
        _hex("idempotency_key"),
        _hex("body_sha256"),
        sa.Column("response", sa.LargeBinary(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        _whole_second("submissions", "received_at"),
        sa.UniqueConstraint("member_id", "idempotency_key", name="uq_submissions_member_idempotency_key"),
    )
    op.create_table(
        "pledge_locks",
        _uuid("lock_id", primary_key=True),
        _uuid("member_id"),
        _hex("asset_token"),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("acquired_seq", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("released_seq", sa.BigInteger(), nullable=True),
        _uuid("submission_id"),
        sa.CheckConstraint("state IN ('LOCKED', 'RELEASED')", name="ck_pledge_locks_state"),
        sa.CheckConstraint(
            "(state = 'LOCKED') = (released_seq IS NULL)", name="ck_pledge_locks_released_seq"
        ),
    )
    op.create_index(
        "uq_pledge_locks_active_asset_token",
        "pledge_locks",
        ["asset_token"],
        unique=True,
        postgresql_where=sa.text("state = 'LOCKED'"),
    )
    op.create_table(
        "lock_field_tokens",
        _uuid("lock_id"),
        sa.Column("token_kind", sa.Text(), nullable=False),
        _hex("token"),
        sa.PrimaryKeyConstraint("lock_id", "token_kind", name="pk_lock_field_tokens"),
        sa.ForeignKeyConstraint(["lock_id"], ["pledge_locks.lock_id"], name="fk_lock_field_tokens_lock"),
        sa.CheckConstraint(_one_of("token_kind", FIELD_KINDS), name="ck_lock_field_tokens_token_kind"),
    )


def _match_columns() -> tuple[sa.Column[Any], ...]:
    return (
        sa.Column("match_kind", sa.Text(), nullable=False),
        sa.Column("match_basis", sa.Text(), nullable=False),
        sa.Column("kinds_matched", postgresql.ARRAY(sa.Text()), nullable=False),
    )


def _matches_and_cases() -> None:
    op.create_table(
        "match_candidates",
        sa.Column("detected_seq", sa.BigInteger(), primary_key=True, autoincrement=False),
        _uuid("submission_id"),
        _uuid("claimant_member_id"),
        _hex("claimant_asset_token"),
        _uuid("lock_id"),
        *_match_columns(),
        sa.CheckConstraint("match_kind IN ('EXACT', 'LIKELY')", name="ck_match_candidates_match_kind"),
        sa.CheckConstraint("match_basis IN ('ASSET', 'FIELDS')", name="ck_match_candidates_match_basis"),
        sa.CheckConstraint(_kinds_list("kinds_matched"), name="ck_match_candidates_kinds_matched"),
    )
    positions = "IN ('DATA_ERROR', 'CONFIRMED_DOUBLE_PLEDGE')"
    op.create_table(
        "conflict_cases",
        _uuid("case_id", primary_key=True),
        _uuid("lock_id"),
        _uuid("holder_member_id"),
        _uuid("claimant_member_id"),
        _hex("claimant_asset_token"),
        *_match_columns(),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("opened_seq", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("resolved_seq", sa.BigInteger(), nullable=True),
        sa.Column("holder_position", sa.Text(), nullable=True),
        sa.Column("claimant_position", sa.Text(), nullable=True),
        sa.CheckConstraint("match_kind IN ('EXACT', 'LIKELY')", name="ck_conflict_cases_match_kind"),
        sa.CheckConstraint("match_basis IN ('ASSET', 'FIELDS')", name="ck_conflict_cases_match_basis"),
        sa.CheckConstraint(_kinds_list("kinds_matched"), name="ck_conflict_cases_kinds_matched"),
        sa.CheckConstraint(
            "status IN ('OPEN', 'CLEARED_DATA_ERROR', 'CLEARED_LATE_RELEASE', 'CONFIRMED')",
            name="ck_conflict_cases_status",
        ),
        sa.CheckConstraint(
            "(status = 'OPEN') = (resolved_seq IS NULL)", name="ck_conflict_cases_resolved_seq"
        ),
        sa.CheckConstraint(f"holder_position {positions}", name="ck_conflict_cases_holder_position"),
        sa.CheckConstraint(f"claimant_position {positions}", name="ck_conflict_cases_claimant_position"),
    )


def _signed_records() -> None:
    op.create_table(
        "certificates",
        _uuid("certificate_id", primary_key=True),
        _uuid("member_id"),
        _uuid("submission_id"),
        sa.Column("as_of_seq", sa.BigInteger(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        _hex("body_hash"),
        sa.Column("signature", sa.Text(), nullable=False),
        sa.Column("signing_key_id", sa.Text(), nullable=False),
        sa.UniqueConstraint("submission_id", name="uq_certificates_submission_id"),
        sa.CheckConstraint("body IS JSON OBJECT WITH UNIQUE KEYS", name="ck_certificates_body"),
        sa.CheckConstraint(f"signature {SIGNATURE}", name="ck_certificates_signature"),
        sa.CheckConstraint(f"signing_key_id {KEY_ID}", name="ck_certificates_signing_key_id"),
    )
    op.create_table(
        "checkpoints",
        sa.Column("checkpoint_seq", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("last_event_seq", sa.BigInteger(), nullable=False),
        _hex("head_hash"),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        sa.Column("signing_key_id", sa.Text(), nullable=False),
        sa.CheckConstraint("checkpoint_seq >= 1", name="ck_checkpoints_checkpoint_seq"),
        sa.CheckConstraint("last_event_seq >= 1", name="ck_checkpoints_last_event_seq"),
        _whole_second("checkpoints", "signed_at"),
        sa.CheckConstraint(f"signature {SIGNATURE}", name="ck_checkpoints_signature"),
        sa.CheckConstraint(f"signing_key_id {KEY_ID}", name="ck_checkpoints_signing_key_id"),
    )


def _delivery() -> None:
    op.create_table(
        "outbox",
        _uuid("message_id", primary_key=True),
        _uuid("member_id"),
        sa.Column("position", sa.BigInteger(), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("acked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("member_id", "position", name="uq_outbox_member_position"),
        sa.CheckConstraint("position >= 1", name="ck_outbox_position"),
        sa.CheckConstraint("type IN ('ALERT', 'CASE_UPDATE', 'CHECKPOINT')", name="ck_outbox_type"),
        sa.CheckConstraint("payload IS JSON OBJECT WITH UNIQUE KEYS", name="ck_outbox_payload"),
        _whole_second("outbox", "created_at"),
    )
    op.create_table(
        "access_log",
        _uuid("access_id", primary_key=True),
        sa.Column("route", sa.Text(), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        _uuid("credential_id", nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        # Decision 6: the route template, never a raw path or a query string.
        sa.CheckConstraint("route ~ '^/[A-Za-z0-9_/{}-]*$'", name="ck_access_log_route"),
        sa.CheckConstraint("status BETWEEN 100 AND 599", name="ck_access_log_status"),
    )


def upgrade() -> None:
    """Create the ledger and the projection tables with their checks."""
    _ledger()
    _members()
    _submissions_and_locks()
    _matches_and_cases()
    _signed_records()
    _delivery()


def downgrade() -> None:
    """Drop every table of this revision."""
    op.drop_index("uq_pledge_locks_active_asset_token", table_name="pledge_locks")
    for table in TABLES:
        op.drop_table(table)
