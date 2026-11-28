"""The scorecard's inputs: the answer key's checks, observed items, raw values and the privacy scanners."""

from __future__ import annotations

import json
import re

import pytest

from eval_testkit.builders import case, case_row, expected
from onepledge_evaluation.errors import DataSetError
from onepledge_evaluation.scorecard.answer_key import AnswerKey
from onepledge_evaluation.scorecard.observation import parse_item
from onepledge_evaluation.scorecard.privacy import TokenScanner, identity_leaks, log_text, scan_bodies
from onepledge_evaluation.scorecard.raw_values import amount_forms, date_forms, row_values, tape_rows

pytestmark = pytest.mark.unit

SUMMIT_TAPE = (
    "﻿Loan #,VIN,Cust ID,Orig Date,Orig Amt,Curr Bal,APR,Term,Year,Make,Model,State\r\n"
    'SAF-1234567-01,1HGCM82633A004352,C1234567,03/14/2025,"$23,450.17","$19,001.05",12.5,60,2024,Honda,Accord,NJ\r\n'
    "\r\n"
    'SAF-7654321-02,1hgcm82633a004352,C7654321,14-Aug-2025,"$8,000.00","$7,000.00",12.5,60,2024,Honda,Accord,NJ\r\n'
    'TOTAL,,,,,"$26,001.05",,,,,,\r\n'
)
LAKESIDE_TAPE = (
    "loan_id,vehicle_vin,borrower_id,origination_date,original_amount,current_balance,apr_pct,term_months,"
    "vehicle_year,vehicle_make,vehicle_model,title_state\n"
    "LMC12345678,5YJ3E1EA7KF000001,LK-123456,2025-02-01,31000.50,29000.10,6.1,72,2019,Tesla,Model 3,NY\n"
)


def test_tape_rows_are_numbered_after_the_header_with_blank_lines_skipped() -> None:
    rows = tape_rows(SUMMIT_TAPE.encode("utf-8"))
    assert len(rows) == 3
    assert rows[1]["Cust ID"] == "C7654321"
    assert rows[2]["Loan #"] == "TOTAL"


def test_every_form_of_a_summit_row_is_searched_for() -> None:
    values = row_values(tape_rows(SUMMIT_TAPE.encode("utf-8"))[0])
    assert {"1HGCM82633A004352", "C1234567", "SAF-1234567-01"} <= values
    assert {"2345017", "23450.17", "$23,450.17", "1900105", "19001.05", "$19,001.05"} <= values
    assert {"2025-03-14", "03/14/2025", "14-Mar-2025"} <= values


def test_a_lakeside_row_gives_its_reference_with_and_without_the_separator() -> None:
    values = row_values(tape_rows(LAKESIDE_TAPE.encode("utf-8"))[0])
    assert {"LK-123456", "LK123456", "LMC12345678", "5YJ3E1EA7KF000001", "3100050", "$31,000.50"} <= values
    assert {"2025-02-01", "02/01/2025", "01-Feb-2025"} <= values


def test_a_lower_case_vin_is_searched_for_as_written_and_upper_cased() -> None:
    values = row_values(tape_rows(SUMMIT_TAPE.encode("utf-8"))[1])
    assert {"1hgcm82633a004352", "1HGCM82633A004352", "14-Aug-2025", "08/14/2025"} <= values


@pytest.mark.parametrize("text", ["N/A", "", "-23450.00", "0", "abc"])
def test_a_cell_that_is_not_a_positive_amount_gives_no_amount(text: str) -> None:
    assert amount_forms(text) == set()


@pytest.mark.parametrize("text", ["13/45/2026", "2026-02-30", "31-Foo-2026", "", "2026/01/01"])
def test_a_cell_that_is_not_a_date_gives_no_date(text: str) -> None:
    assert date_forms(text) == set()


def test_a_value_counts_only_as_a_whole_token_in_any_case() -> None:
    scanner = TokenScanner({"1HGCM82633A004352", "2345017", "$23,450.17", "SAF-1234567-01"})
    assert scanner.size == 4
    assert scanner.count('{"vin": "1hgcm82633a004352"}') == 1
    assert scanner.count("token a2345017b and 12345017 and 23450170") == 0
    assert scanner.count("amount 2345017, again (2345017)") == 2
    assert scanner.count("paid $23,450.17.") == 1
    assert scanner.count("paid x$23,450.17") == 0  # a letter before the value: not delimited
    assert scanner.count("paid $23,450.178") == 0
    assert scanner.count("loan SAF-1234567-01 and SAF-1234567-012") == 1
    assert scanner.count("") == 0


def test_a_log_line_is_scanned_without_its_timestamp() -> None:
    line = json.dumps({"ts": "2025-03-14T00:00:00Z", "event": "tape_received", "count": 3})
    assert "2025-03-14" not in log_text(line)
    assert "tape_received" in log_text(line)
    assert log_text("not json") == "not json"
    assert log_text("[1, 2]") == "[1, 2]"


def test_received_bodies_are_scanned_one_by_one() -> None:
    scanner = TokenScanner({"C1234567"})
    received: list[dict[str, object]] = [
        {"requests": [{"path": "/v1/evaluate", "body": '{"x": "C1234567"}'}, {"path": "/v1/x"}]},
        {"requests": "not a list"},
    ]
    assert scan_bodies(scanner, received) == 1


def test_an_alert_naming_another_bank_by_code_name_or_member_id_is_a_leak() -> None:
    identities = {
        "HARBOR": ["HARBOR", "Harbor Bank", "m-harbor"],
        "CALDER": ["CALDER", "Calder Credit Fund", "m-c"],
    }
    alerts: dict[str, list[dict[str, object]]] = {
        "HARBOR": [{"explanation_text": "Another member holds a lock."}, {"note": "seen at calder"}],
        "CALDER": [{"explanation_text": "x", "loan_id": "M-HARBOR-1"}],
    }
    assert identity_leaks(alerts, identities) == 2


def test_an_observed_item_keeps_its_issues_checks_and_registry_item() -> None:
    item = {
        "row_number": 7,
        "disposition": "ACCEPTED_NEW",
        "loan_id": "8c1d8f4e-5e2a-4c8f-9a51-0d4c2b7e9f10",
        "issues": [{"problem": "VIN_CASE_NORMALISED", "action": "FIXED"}, "noise"],
        "checks": [{"check_type": "TITLE_EXISTS", "result": "FAIL", "reason_code": "NO_TITLE_RECORD"}],
        "registry": None,
    }
    observed = parse_item("S10", "HARBOR", item)
    assert observed.outcome == "HELD_LOCAL"
    assert observed.problems("FIXED") == {"VIN_CASE_NORMALISED"}
    assert observed.checks == {"TITLE_EXISTS": ("FAIL", "NO_TITLE_RECORD")}
    assert "failed TITLE_EXISTS" in observed.summary()
    with pytest.raises(Exception, match="row number"):
        parse_item("S10", "HARBOR", {"disposition": "REJECTED"})


def document(cases: list[dict[str, object]]) -> dict[str, object]:
    return {
        "seed": 1,
        "profile": "small",
        "inherent_fixes": {},
        "cases": cases,
        "messiness": [],
        "baseline": {"expected": {"disposition": "ACCEPTED", "outcome": "LOCKED", "alert": None}},
    }


def test_the_answer_key_parses_cases_with_their_expectations() -> None:
    parsed = AnswerKey.parse(
        document(
            [case("C-1", "T", "FRAUD", [case_row("S01", 3, expected("HELD_LOCAL", failed_checks=["X"]))])]
        )
    )
    assert parsed.cases[0].rows[0].ref.row_number == 3
    assert parsed.cases[0].rows[0].expected.failed_checks == {"X"}
    assert parsed.baseline.outcome == "LOCKED" and parsed.baseline.alert is None


@pytest.mark.parametrize(
    "broken",
    [
        {"seed": "1"},
        {"cases": "none"},
        {"cases": [case("C-1", "T", "FRAUD", [{**case_row("S01", 1, expected()), "row_number": 0}])]},
        {"cases": [case("C-1", "T", "FRAUD", [case_row("S01", 1, expected(failed_checks="X"))])]},
        {"cases": [case("C-1", "T", "FRAUD", [case_row("S01", 1, expected(failed_check_reasons=[1]))])]},
        {"cases": [{"case_id": 1}]},
    ],
    ids=["seed", "cases", "row number", "failed checks", "reasons", "case id"],
)
def test_an_answer_key_of_the_wrong_form_is_refused_by_name(broken: dict[str, object]) -> None:
    with pytest.raises(DataSetError, match=re.escape("answer_key/answer_key.json")):
        AnswerKey.parse({**document([]), **broken})
