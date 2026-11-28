"""`onepledge-bank lineage show` prints the same content as `GET /v1/loans/{id}/lineage` (SPEC 17.3;
RUBRIC AUD-04): every field of the lineage document, with its name and its value, as aligned sections
at most 100 columns wide.

The fields are taken from the document itself (`documents.lineage`), never from a list written here,
so a field the API gains and the text leaves out fails this test. The loan is the scene of the read
port tests: one tape, cleaning issues, four checks with evidence, a sent and answered registry
request, a verified certificate, tokens, an alert with its explanation and the audit entries.
"""

from __future__ import annotations

import argparse
import io

import pytest

from bank_testkit.backends import PortWorld, memory_backend
from bank_testkit.documents import leaves, part, spelled, squeezed
from bank_testkit.read_scene import scene
from onepledge_bank_agent.application.read_models import LineageView
from onepledge_bank_agent.application.read_sensitive import GetLoanLineage
from onepledge_bank_agent.application.requester import Requester
from onepledge_bank_agent.domain.canonical_json import JsonValue
from onepledge_bank_agent.interface.cli.loan_commands import print_lineage
from onepledge_bank_agent.interface.cli.output import WIDTH, Output
from onepledge_bank_agent.interface.http import documents

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def lineage() -> LineageView:
    world = PortWorld(memory_backend())
    made = scene(world)
    return GetLoanLineage(world.reads, world.units).execute(made.locked.loan_id, Requester.command_line())


def _text(view: LineageView, *, full: bool, wide: bool = False) -> str:
    out = io.StringIO()
    print_lineage(view, argparse.Namespace(full=full), Output(out, io.StringIO(), wide=wide))
    return out.getvalue()


def test_the_scene_has_every_part_of_a_lineage(lineage: LineageView) -> None:
    document: JsonValue = documents.lineage(lineage)
    for name in ("registry_request", "certificate", "checks", "cleaning_issues"):
        assert part(document, "steps", 0, name)
    assert part(document, "alerts") and part(document, "tokens") and part(document, "audit")


def test_every_field_of_the_lineage_document_is_in_the_text_with_its_name(lineage: LineageView) -> None:
    text = _text(lineage, full=True)
    whole = squeezed(text)
    missing = [
        (name, value)
        for name, value in leaves(documents.lineage(lineage))
        if name and (squeezed(spelled(value)) not in whole or name not in text)
    ]
    assert missing == []


def test_the_named_parts_of_spec_17_3_are_there(lineage: LineageView) -> None:
    text = _text(lineage, full=True)
    checks = part(documents.lineage(lineage), "steps", 0, "checks")
    assert isinstance(checks, list) and len(checks) == 4
    for check in checks:
        for name, value in leaves(part(check, "evidence")):
            assert name in text and squeezed(spelled(value)) in squeezed(text)
    for name in (
        "idempotency_key",
        "match_kind",
        "match_basis",
        "kinds_matched",
        "as_of_seq",
        "explanation_text",
    ):
        assert name in text


def test_the_text_is_at_most_100_columns_and_hashes_are_short_unless_full(lineage: LineageView) -> None:
    text = _text(lineage, full=False)
    assert all(len(line) <= WIDTH for line in text.splitlines())
    key = part(documents.lineage(lineage), "steps", 0, "registry_request", "idempotency_key")
    assert str(key) not in text and f"{str(key)[:12]}..." in text
    assert str(key) in _text(lineage, full=True, wide=True)
