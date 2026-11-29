"""The raw values of the planted case rows, in every form they could be written (SPEC 20.4, privacy).

For each row of a planted case the tape file is read as the lender sent it (both header styles,
data rows numbered from 1 after the header, blank lines skipped, as the bank agent numbers them,
SPEC 10.2) and these values are taken: the VIN as written and upper cased with spaces and hyphens
removed; the borrower reference as written and without separators; the lender's loan number; the
original amount and the balance in cents, as `d.dd` and as `$d,ddd.dd`; the origination date as
`YYYY-MM-DD`, `MM/DD/YYYY` and `DD-Mon-YYYY`. Empty cells give no value.
"""

from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from onepledge_evaluation.dataset import DataSet, Manifest
from onepledge_evaluation.scorecard.answer_key import AnswerKey
from onepledge_evaluation.text_values import IntegerIssue, parse_integer_text

_COLUMNS = {
    "vin": ("VIN", "vehicle_vin"),
    "borrower": ("Cust ID", "borrower_id"),
    "loan_number": ("Loan #", "loan_id"),
    "date": ("Orig Date", "origination_date"),
    "amount": ("Orig Amt", "original_amount"),
    "balance": ("Curr Bal", "current_balance"),
}
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_CENT = Decimal("0.01")
_MAX_TAPE_BYTES = 5 * 1024 * 1024


def tape_rows(content: bytes) -> list[dict[str, str]]:
    """The data rows of a tape as header to cell, numbered from 1 after the header, blanks skipped."""
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text, newline=""))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return []
    header = [cell.strip() for cell in rows[0]]
    return [dict(zip(header, row, strict=False)) for row in rows[1:]]


def _cell(row: dict[str, str], field: str) -> str:
    for column in _COLUMNS[field]:
        if column in row:
            return row[column].strip()
    return ""


def amount_forms(text: str) -> set[str]:
    """An amount cell as cents, as `d.dd` and as `$d,ddd.dd`; nothing when it is not an amount."""
    cleaned = text.replace("$", "").replace(",", "").strip()
    try:
        value = Decimal(cleaned).quantize(_CENT)
    except InvalidOperation:
        return set()
    if not value.is_finite() or value <= 0:
        return set()
    cents = int(value * 100)
    return {str(cents), f"{value:.2f}", f"${value:,.2f}"}


def _day(text: str) -> date | None:
    """The calendar day of `YYYY-MM-DD`, `MM/DD/YYYY` or `DD-Mon-YYYY` (English month names)."""
    parts: list[str]
    if len(text) == len("2026-01-31") and text[4] == "-" and text[7] == "-":
        parts = [text[0:4], text[5:7], text[8:10]]
    elif len(text) == len("01/31/2026") and text[2] == "/" and text[5] == "/":
        parts = [text[6:10], text[0:2], text[3:5]]
    elif len(text) == len("31-Jan-2026") and text[2] == "-" and text[6] == "-" and text[3:6] in _MONTHS:
        parts = [text[7:11], f"{_MONTHS.index(text[3:6]) + 1:02d}", text[0:2]]
    else:
        return None
    numbers = [parse_integer_text(part, 0, 9999) for part in parts]
    if not all(isinstance(number, int) and not isinstance(number, IntegerIssue) for number in numbers):
        return None
    try:
        return date(int(numbers[0]), int(numbers[1]), int(numbers[2]))
    except ValueError:
        return None


def date_forms(text: str) -> set[str]:
    """A date cell in the three formats; nothing when it is not a date."""
    day = _day(text)
    if day is None:
        return set()
    month = _MONTHS[day.month - 1]
    return {
        f"{day.year:04d}-{day.month:02d}-{day.day:02d}",
        f"{day.month:02d}/{day.day:02d}/{day.year:04d}",
        f"{day.day:02d}-{month}-{day.year:04d}",
    }


def row_values(row: dict[str, str]) -> set[str]:
    """Every raw value of one tape row, in every form searched for."""
    values: set[str] = set()
    vin, borrower = _cell(row, "vin"), _cell(row, "borrower")
    for text in (
        vin,
        vin.upper().replace(" ", "").replace("-", ""),
        borrower,
        borrower.replace("-", ""),
        _cell(row, "loan_number"),
    ):
        if text:
            values.add(text)
    values |= amount_forms(_cell(row, "amount")) | amount_forms(_cell(row, "balance"))
    values |= date_forms(_cell(row, "date"))
    return values


def planted_values(key: AnswerKey, data: DataSet, manifest: Manifest) -> set[str]:
    """The raw values of every row of every planted case of the key."""
    files = {step.step_id: step.file for step in manifest.steps}
    rows_by_step: dict[str, list[dict[str, str]]] = {}
    values: set[str] = set()
    for case in key.cases:
        for case_row in case.rows:
            step_id = case_row.ref.step_id
            if step_id not in rows_by_step:
                rows_by_step[step_id] = tape_rows(data.read_bytes(files[step_id], "manifest.json"))
            rows = rows_by_step[step_id]
            if 1 <= case_row.ref.row_number <= len(rows):
                values |= row_values(rows[case_row.ref.row_number - 1])
    return values
