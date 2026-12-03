"""`registry/scripts/scan_raw_values.py`, the raw value scan of WP9: its value forms and its search.

The script is loaded from its path, as `join_bank.sh` runs it. The unit tests check the forms taken
from both lenders' tape formats and the whole-token rule; the integration test scans a scratch
registry database after `db migrate` (nothing found) and again with one VIN written into a table
(found, counted by table and kind, the value never printed).
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from conftest import ScratchDatabase

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "scan_raw_values.py"
PROGRAM = str(Path(sys.executable).parent / "onepledge-registry")
SUMMIT = (
    "﻿Loan #,VIN,Cust ID,Orig Date,Orig Amt,Curr Bal,APR,Term,Year,Make,Model,State\r\n"
    'SAF-2253103-49,5YJU015D8F2712289,C2562955,06/17/2025,"$37,895.18","$29,663.45",'
    "24.2,48,2015,Tesla,Model 3,NY\r\n"
    'TOTAL,,,,"$37,895.18","$29,663.45",,,,,,\r\n'
    "\r\n"
)
LAKESIDE = (
    "loan_id,vehicle_vin,borrower_id,origination_date,original_amount,current_balance,apr_pct,term_months,"
    "vehicle_year,vehicle_make,vehicle_model,title_state\n"
    "LMC95448562,1ftw-ujcd8h4762402,LK-530179,2025-01-09,15866.82,9645.64,5.1,48,2017,Ford,Escape,NY\n"
)


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("scan_raw_values", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


scan = load()


def forms(tape: str) -> set[tuple[str, str]]:
    return {pair for row in scan.tape_rows(tape.encode("utf-8")) for pair in scan.row_values(row)}


@pytest.mark.unit
def test_a_summit_row_gives_every_form_the_scorecard_searches_for() -> None:
    assert {
        ("VIN", "5YJU015D8F2712289"),
        ("BORROWER", "C2562955"),
        ("LOAN_NUMBER", "SAF-2253103-49"),
        ("DATE", "2025-06-17"),
        ("DATE", "06/17/2025"),
        ("DATE", "17-Jun-2025"),
        ("AMOUNT", "37895.18"),
        ("AMOUNT", "$37,895.18"),
        ("BALANCE", "29663.45"),
        ("BALANCE", "$29,663.45"),
    } <= forms(SUMMIT)


@pytest.mark.unit
def test_a_lakeside_row_adds_the_cleaned_vin_and_the_reference_without_separators() -> None:
    found = forms(LAKESIDE)
    assert {("VIN", "1ftw-ujcd8h4762402"), ("VIN", "1FTWUJCD8H4762402")} <= found
    assert {("BORROWER", "LK-530179"), ("BORROWER", "LK530179"), ("DATE", "09-Jan-2025")} <= found
    assert {("AMOUNT", "15866.82"), ("AMOUNT", "$15,866.82"), ("BALANCE", "9645.64")} <= found


@pytest.mark.unit
@pytest.mark.parametrize("text", ["2025-13-01", "17/06/2025x", "", "n/a"])
def test_a_cell_that_is_not_a_date_gives_no_date_form(text: str) -> None:
    assert scan.date_forms(text) == set()


@pytest.mark.unit
def test_a_value_counts_only_as_a_whole_token_without_regard_to_case() -> None:
    scanner = scan.TokenScanner({"5YJU015D8F2712289": "VIN", "$37,895.18": "AMOUNT", "2562955": "BORROWER"})
    assert list(scanner.kinds_in('{"vin": "5yju015d8f2712289"}')) == ["VIN"]
    assert list(scanner.kinds_in("(1,$37,895.18)")) == ["AMOUNT"]
    assert list(scanner.kinds_in("x5YJU015D8F2712289 5YJU015D8F27122890 37,895.18")) == []
    assert list(scanner.kinds_in("e22fc7ef2562955a 02562955 2562955.5")) == ["BORROWER"]


@pytest.mark.integration
def test_a_registry_database_holds_no_value_until_one_is_written_into_it(
    make_database: Callable[..., ScratchDatabase], tmp_path: Path
) -> None:
    database = make_database()
    migrate = subprocess.run(  # noqa: S603 - the registry's own console script
        [PROGRAM, "db", "migrate"], env=database.environment(), capture_output=True, text=True, check=False
    )
    assert migrate.returncode == 0, migrate.stderr
    tapes = tmp_path / "tapes" / "HARBOR"
    tapes.mkdir(parents=True)
    (tapes / "S01.csv").write_text(SUMMIT, encoding="utf-8", newline="")
    name = database.target.database
    scanner = scan.TokenScanner(scan.raw_values(tmp_path)[0])
    clean = scan.scan_database(database.admin_url, name, scanner)
    assert (clean.rows > 0, sum(clean.hits.values())) == (True, 0)
    database.execute("CREATE TABLE probe (note text)", role="admin")
    database.execute("INSERT INTO probe VALUES ('pledged 5YJU015D8F2712289 on 06/17/2025')", role="admin")
    found = scan.scan_database(database.admin_url, name, scanner)
    assert dict(found.hits) == {("probe", "VIN"): 1, ("probe", "DATE"): 1}
    assert "5YJU015D8F2712289" not in scan.report(found)
