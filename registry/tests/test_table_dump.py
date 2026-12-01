"""WP7 done-check: after a pledge of a known VIN's tokens, a dump of the registry holds no raw value.

The known preimage is the loan of `contracts/examples/vectors/tokenization.json`: its VIN, borrower,
lender and date are the raw values, and its eight `token`s are what the bank sends after the two
key holders. The pledge goes through `POST /v1/submissions`, then the case, ledger and access routes
are read, so every table that WP4 to WP7 write has rows. The dump is every row of every table,
read as text by the superuser.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from conftest import Registry

pytestmark = [pytest.mark.integration, pytest.mark.contract]

VECTOR = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/examples/vectors/tokenization.json").read_text("utf-8")
)
TOKENS = {entry["kind"]: entry["token"] for entry in VECTOR["tokens"]}
LOAN = VECTOR["loan"]
TABLES = (
    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' "
    "AND table_type = 'BASE TABLE' ORDER BY table_name"
)


def pledge_of_the_vector_loan() -> dict[str, Any]:
    fields = {kind: token for kind, token in TOKENS.items() if kind != "ASSET"}
    item = {"item_ref": str(uuid.uuid4()), "asset_token": TOKENS["ASSET"], "field_tokens": fields}
    return {"schema_version": 1, "kind": "PLEDGE", "key_version": VECTOR["key_version"], "items": [item]}


def dump(registry: Registry) -> str:
    """Every row of every table of the registry database, as PostgreSQL writes a row as text."""
    tables = [str(row[0]) for row in registry.database.rows(TABLES, role="admin")]
    lines: list[str] = []
    for table in tables:
        rows = registry.database.rows(f"SELECT t::text FROM {table} t", role="admin")  # noqa: S608 - a catalog name
        lines.extend(f"{table}: {row[0]}" for row in rows)
    return "\n".join(lines)


def test_a_dump_after_a_pledge_of_a_known_vin_holds_its_tokens_and_no_raw_value(
    make_registry: Callable[..., Registry],
) -> None:
    registry = make_registry()
    first = registry.post(0, pledge_of_the_vector_loan())
    second = registry.post(1, pledge_of_the_vector_loan())
    assert (first.status_code, second.status_code) == (201, 201)
    assert second.json()["results"][0]["result"] == "CONFLICT"
    for member in (0, 1):
        member_key = [("X-API-Key", registry.database.api_keys[member])]
        assert registry.api.request("GET", "/v1/cases", headers=member_key).status_code == 200
    auditor = [("X-API-Key", registry.database.auditor_key)]
    assert registry.api.request("GET", "/v1/ledger/events?view=full", headers=auditor).status_code == 200
    text = dump(registry)
    for table in (
        "ledger_events",
        "pledge_locks",
        "lock_field_tokens",
        "conflict_cases",
        "outbox",
        "access_log",
    ):
        assert f"{table}: " in text
    for token in TOKENS.values():
        assert token in text
    for raw in (LOAN["vin"], LOAN["borrower_ref"], LOAN["lender_lei"], LOAN["origination_date"]):
        assert raw not in text
    for canonical in (entry["canonical_value"] for entry in VECTOR["tokens"]):
        assert canonical not in text
    for key in (*registry.database.api_keys, registry.database.auditor_key):
        assert key not in text
