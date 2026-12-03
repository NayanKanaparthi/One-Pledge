"""`ledger_events` is insert-only, by trigger and by privilege, the owner included (SPEC 5.1).

- A row trigger refuses every UPDATE and DELETE, and a statement trigger refuses TRUNCATE,
  whoever runs them, a superuser included, while the triggers are enabled.
- The owner role revokes UPDATE, DELETE and TRUNCATE on the table from itself, so its own
  statements fail on the privilege check before the trigger is reached. The app role is never
  granted them (0003).
- An insert trigger refuses an event that does not extend the head: its seq must be the head's
  seq plus 1 (1 on an empty ledger) and its `prev_hash` the head's `event_hash` (64 zeros at seq
  1), so `seq` stays gapless and chained whatever the writer (decision 5).

Revision ID: 0002_ledger_guard
Revises: 0001_schema
"""

from __future__ import annotations

from alembic import op

revision = "0002_ledger_guard"
down_revision = "0001_schema"
branch_labels = None
depends_on = None

REFUSE_CHANGE = """
CREATE FUNCTION ledger_events_refuse_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    RAISE EXCEPTION 'ledger_events is insert-only: % is refused', TG_OP
        USING ERRCODE = 'raise_exception';
END
$$
"""

CHECK_LINK = """
CREATE FUNCTION ledger_events_check_link() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE
    head_seq bigint := 0;
    head_hash text := repeat('0', 64);
BEGIN
    SELECT seq, event_hash INTO head_seq, head_hash FROM ledger_events ORDER BY seq DESC LIMIT 1;
    IF NOT FOUND THEN
        head_seq := 0;
        head_hash := repeat('0', 64);
    END IF;
    IF NEW.seq <> head_seq + 1 OR NEW.prev_hash <> head_hash THEN
        RAISE EXCEPTION 'ledger_events: a new event must extend the head of the chain'
            USING ERRCODE = 'raise_exception';
    END IF;
    RETURN NEW;
END
$$
"""


def upgrade() -> None:
    """Create the triggers and drop the owner's own change privileges."""
    op.execute(REFUSE_CHANGE)
    op.execute(CHECK_LINK)
    op.execute(
        "CREATE TRIGGER ledger_events_no_update_or_delete BEFORE UPDATE OR DELETE ON ledger_events "
        "FOR EACH ROW EXECUTE FUNCTION ledger_events_refuse_change()"
    )
    op.execute(
        "CREATE TRIGGER ledger_events_no_truncate BEFORE TRUNCATE ON ledger_events "
        "FOR EACH STATEMENT EXECUTE FUNCTION ledger_events_refuse_change()"
    )
    op.execute(
        "CREATE TRIGGER ledger_events_extend_head BEFORE INSERT ON ledger_events "
        "FOR EACH ROW EXECUTE FUNCTION ledger_events_check_link()"
    )
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON TABLE ledger_events FROM CURRENT_USER")


def downgrade() -> None:
    """Drop the triggers and their functions, and give the owner its privileges back."""
    op.execute("GRANT UPDATE, DELETE, TRUNCATE ON TABLE ledger_events TO CURRENT_USER")
    op.execute("DROP TRIGGER ledger_events_extend_head ON ledger_events")
    op.execute("DROP TRIGGER ledger_events_no_truncate ON ledger_events")
    op.execute("DROP TRIGGER ledger_events_no_update_or_delete ON ledger_events")
    op.execute("DROP FUNCTION ledger_events_check_link()")
    op.execute("DROP FUNCTION ledger_events_refuse_change()")
