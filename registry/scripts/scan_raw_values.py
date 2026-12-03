"""Search databases for every raw loan value of a data set's tapes (`BUILD_PLAN.md` section 11, WP9).

"Automated scan finds no VIN, name, amount or date in registry or key holder DBs." The values are
read from every data row of every tape under `DATA_DIR/tapes`, in the forms layer 1's scorecard
searches for (`evaluation/.../scorecard/raw_values.py`, written out here, not imported): the VIN as
written and upper cased without spaces and hyphens; the borrower reference (the tapes carry no
person's name; this reference stands for the borrower) as written and without separators; the
lender's loan number; the original amount and the balance as `d.dd` and `$d,ddd.dd`; the
origination date as `YYYY-MM-DD`, `MM/DD/YYYY` and `DD-Mon-YYYY`.

Every row of every table of each named database is read as its PostgreSQL text form, as the
superuser of `PG_ADMIN_URL`, and a value counts only as a whole token (delimited by a character
outside `[A-Za-z0-9]` or by the start or end of the text, compared without regard to case), so a
digit run inside a hex code is not a hit. Hits are counted by kind and table; a value is never
printed. Exit 0 when no database holds a value, 1 when one does or a database cannot be read, 2 for
a usage error.

    python3 registry/scripts/scan_raw_values.py --data-dir var/data/full-20261117 DATABASE [...]
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import TextIO

import psycopg
from psycopg import sql

DEFAULT_ADMIN_URL = "postgresql://postgres@localhost:55432/postgres"
COLUMNS = {
    "VIN": ("VIN", "vehicle_vin"),
    "BORROWER": ("Cust ID", "borrower_id"),
    "LOAN_NUMBER": ("Loan #", "loan_id"),
    "DATE": ("Orig Date", "origination_date"),
    "AMOUNT": ("Orig Amt", "original_amount"),
    "BALANCE": ("Curr Bal", "current_balance"),
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
CENT = Decimal("0.01")
RUN = re.compile(r"[A-Za-z0-9]+")
BORROWER_SEPARATORS = str.maketrans("", "", " -_./")
FETCH_ROWS = 2_000


def tape_rows(content: bytes) -> list[dict[str, str]]:
    """The data rows of a tape as header to cell; blank lines skipped, a BOM ignored."""
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig", errors="replace"), newline=""))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return []
    header = [cell.strip() for cell in rows[0]]
    return [dict(zip(header, row, strict=False)) for row in rows[1:]]


def amount_forms(text: str) -> set[str]:
    """An amount cell as `d.dd` and as `$d,ddd.dd`; nothing when it is not a positive amount."""
    try:
        value = Decimal(text.replace("$", "").replace(",", "").strip()).quantize(CENT)
    except InvalidOperation:
        return set()
    if not value.is_finite() or value <= 0:
        return set()
    return {f"{value:.2f}", f"${value:,.2f}"}


def date_forms(text: str) -> set[str]:
    """A date cell written `YYYY-MM-DD` or `MM/DD/YYYY` in all three spellings; nothing otherwise."""
    parts = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})|(\d{2})/(\d{2})/(\d{4})", text.strip())
    if parts is None:
        return set()
    iso, slashed = parts.group(1, 2, 3), parts.group(6, 4, 5)
    year, month, day = (int(part) for part in (iso if parts.group(1) else slashed))
    try:
        moment = date(year, month, day)
    except ValueError:
        return set()
    return {
        moment.isoformat(),
        f"{moment.month:02d}/{moment.day:02d}/{moment.year:04d}",
        f"{moment.day:02d}-{MONTHS[moment.month - 1]}-{moment.year:04d}",
    }


def cell(row: dict[str, str], kind: str) -> str:
    for column in COLUMNS[kind]:
        if column in row:
            return row[column].strip()
    return ""


def row_values(row: dict[str, str]) -> Iterator[tuple[str, str]]:
    """Every searched form of one tape row, as (kind, value); empty cells give nothing."""
    vin = cell(row, "VIN")
    if vin:
        yield from (("VIN", form) for form in {vin, vin.upper().replace(" ", "").replace("-", "")})
    borrower = cell(row, "BORROWER")
    if borrower:
        forms = {borrower, borrower.translate(BORROWER_SEPARATORS)}
        yield from (("BORROWER", form) for form in forms)
    loan_number = cell(row, "LOAN_NUMBER")
    if loan_number:
        yield "LOAN_NUMBER", loan_number
    for kind in ("AMOUNT", "BALANCE"):
        yield from ((kind, form) for form in amount_forms(cell(row, kind)))
    yield from (("DATE", form) for form in date_forms(cell(row, "DATE")))


def raw_values(data_dir: Path) -> tuple[dict[str, str], int]:
    """Every searched value of every tape (value to kind) and the number of tapes read."""
    tapes = sorted((data_dir / "tapes").rglob("*.csv"))
    values: dict[str, str] = {}
    for tape in tapes:
        for row in tape_rows(tape.read_bytes()):
            for kind, value in row_values(row):
                if RUN.search(value):
                    values.setdefault(value, kind)
    return values, len(tapes)


@dataclass
class TokenScanner:
    """Finds whole-token occurrences of a fixed set of values, indexed by each value's first run."""

    values: dict[str, str]
    _by_first_run: dict[str, list[tuple[str, str, str]]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for value, kind in self.values.items():
            first = RUN.search(value)
            if first is None:
                continue
            lowered = value.lower()
            prefix, rest = lowered[: first.start()], lowered[first.start() :]
            self._by_first_run.setdefault(first.group(0).lower(), []).append((prefix, rest, kind))

    def kinds_in(self, text: str) -> Iterator[str]:
        """The kind of every value that occurs in `text` as a whole token, once per occurrence."""
        lowered = text.lower()
        for match in RUN.finditer(lowered):
            for prefix, rest, kind in self._by_first_run.get(match.group(0), ()):
                start, end = match.start(), match.start() + len(rest)
                if not lowered.startswith(rest, start) or lowered[start - len(prefix) : start] != prefix:
                    continue
                if end < len(lowered) and lowered[end].isascii() and lowered[end].isalnum():
                    continue
                before = start - len(prefix) - 1
                if before >= 0 and lowered[before].isascii() and lowered[before].isalnum():
                    continue
                yield kind


@dataclass(frozen=True)
class DatabaseScan:
    database: str
    tables: int
    rows: int
    hits: Counter[tuple[str, str]]


def database_url(admin_url: str, database: str) -> str:
    """The superuser URL with its database replaced."""
    base, _, _ = admin_url.rpartition("/")
    return f"{base}/{database}"


def scan_database(admin_url: str, database: str, scanner: TokenScanner) -> DatabaseScan:
    """Every row of every ordinary table, as its text form, in one read only transaction."""
    hits: Counter[tuple[str, str]] = Counter()
    rows = 0
    with psycopg.connect(database_url(admin_url, database)) as connection:
        connection.read_only = True
        tables = connection.execute(
            "SELECT table_schema, table_name FROM information_schema.tables "
            "WHERE table_type = 'BASE TABLE' AND table_schema NOT IN ('pg_catalog', 'information_schema') "
            "ORDER BY 1, 2"
        ).fetchall()
        for schema, table in tables:
            name = sql.Identifier(schema, table)
            query = sql.SQL("SELECT t::text FROM {} AS t").format(name)
            with connection.cursor(name="scan") as cursor:
                cursor.itersize = FETCH_ROWS
                cursor.execute(query)
                for (text,) in cursor:
                    rows += 1
                    hits.update((table, kind) for kind in scanner.kinds_in(text))
    return DatabaseScan(database, len(tables), rows, hits)


def report(scan: DatabaseScan) -> str:
    found = sum(scan.hits.values())
    line = f"scan: {scan.database}: {scan.tables} tables, {scan.rows:,} rows, {found:,} raw values found"
    if not found:
        return line
    by_table = ", ".join(f"{table} {kind} {count:,}" for (table, kind), count in sorted(scan.hits.items()))
    return f"{line} ({by_table})"


def say(line: str, stream: TextIO = sys.stdout) -> None:
    stream.write(line + "\n")


def parse(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="scan_raw_values.py", description="Search databases for the raw loan values of a data set."
    )
    parser.add_argument("--data-dir", required=True, type=Path, help="the data set of make data")
    parser.add_argument("databases", nargs="+", metavar="DATABASE", help="database names on PG_ADMIN_URL")
    return parser.parse_args(arguments)


def main(arguments: Iterable[str] | None = None) -> int:
    options = parse(list(sys.argv[1:] if arguments is None else arguments))
    values, tapes = raw_values(options.data_dir)
    if not values:
        say(f"scan: no tape rows under {options.data_dir / 'tapes'}; nothing to search for.", sys.stderr)
        return 1
    kinds = Counter(values.values())
    say(
        f"scan: {len(values):,} raw values from {tapes} tapes ("
        + ", ".join(f"{kind} {count:,}" for kind, count in sorted(kinds.items()))
        + ")"
    )
    scanner = TokenScanner(values)
    admin_url = os.environ.get("PG_ADMIN_URL", "").strip() or DEFAULT_ADMIN_URL
    clean = True
    for database in options.databases:
        try:
            scan = scan_database(admin_url, database, scanner)
        except psycopg.Error:
            say(f"scan: the database {database} could not be read as the superuser of PG_ADMIN_URL.")
            clean = False
            continue
        say(report(scan))
        clean = clean and not scan.hits
    say("scan: no raw value in any database" if clean else "scan: raw values found, or a database not read")
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
