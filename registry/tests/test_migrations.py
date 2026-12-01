"""The Alembic layout: `alembic.ini` finds the packaged migrations, one line of revisions (WP4)."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

pytestmark = pytest.mark.unit

PACKAGE = Path(__file__).resolve().parents[1]


def test_alembic_ini_points_at_the_migrations_beside_src() -> None:
    script = ScriptDirectory.from_config(Config(str(PACKAGE / "alembic.ini")))
    assert Path(script.dir).resolve() == (PACKAGE / "migrations").resolve()
    assert (Path(script.dir) / "env.py").is_file()
    assert script.get_heads() == ["0005_auditor_credential"]
    assert [r.revision for r in script.walk_revisions()] == [
        "0005_auditor_credential",
        "0004_submission_counts",
        "0003_grants",
        "0002_ledger_guard",
        "0001_schema",
    ]
