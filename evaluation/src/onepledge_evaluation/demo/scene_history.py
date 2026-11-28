"""Scene 9 of the demo: someone edits history, and every bank sees the break (SPEC 20.5).

It runs after the scorecard has been observed, because it deliberately breaks the stack. Parts a
and b run against the first bank's database through `HistoryEditor`; part c rewrites one past
event of the registry double and signs a new checkpoint over the new head (the double's
`REWRITE_HISTORY` test control), then every bank syncs, reports its integrity, and a release
instruction created afterwards must fail with REGISTRY_INTEGRITY_BROKEN and send nothing.
"""

from __future__ import annotations

from collections.abc import Callable

from onepledge_evaluation.demo.context import DemoContext
from onepledge_evaluation.demo.narrative import short
from onepledge_evaluation.demo.scene import Findings, Scene
from onepledge_evaluation.demo.tamper import HistoryEditor
from onepledge_evaluation.replay.bank_api import Document
from onepledge_evaluation.replay.sessions import OFFICER
from onepledge_evaluation.runtime.topology import REGISTRY

PERMISSION_DENIED = "42501"
REWRITTEN_SEQ = 3
CHAIN_FAILURES = frozenset({"CHAIN_BREAK", "HEAD_MISMATCH"})
HALTED = "REGISTRY_INTEGRITY_BROKEN"


def _section(report: Document, name: str) -> dict[str, object]:
    section = report.get(name)
    return section if isinstance(section, dict) else {}


class SceneNineEditHistory(Scene):
    """Scene 9: someone tries to edit history and the auditor's report shows the break."""

    number = 9
    title = "Someone edits history"

    def __init__(
        self, editor: HistoryEditor, bank: str, release_loan: Callable[[], tuple[str, str] | None]
    ) -> None:
        self._editor = editor
        self._bank = bank
        self._release_loan = release_loan

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Parts a, b and c, each with its assertion."""
        name = context.banks[self._bank].name
        refusals = self._editor.app_role_attempts()
        refused = [r for r in refusals if r.sqlstate == PERMISSION_DENIED]
        findings.say(
            f"(a) {name}'s app role tried {len(refusals)} changes to loans_raw and audit_log; PostgreSQL "
            f"refused {len(refused)} of them (SQLSTATE "
            + ", ".join(sorted({str(r.sqlstate) for r in refusals}))
            + ")."
        )
        findings.expect(len(refused) == len(refusals), "a statement of the app role was not refused")
        self._part_b(context, findings, name)
        self._part_c(context, findings)

    def _part_b(self, context: DemoContext, findings: Findings, name: str) -> None:
        seq = self._editor.edit_audit_entry()
        submission = self._editor.edit_raw_row()
        report = context.client(self._bank).verify(context.officer(self._bank))
        audit, raw = _section(report, "audit_log"), _section(report, "raw_data")
        bad = raw.get("bad_submission_ids")
        bad_ids = [str(item) for item in bad] if isinstance(bad, list) else []
        findings.say(
            f"(b) A superuser disabled the guard triggers, edited audit entry {seq} and one raw row of tape "
            f"{short(str(submission))}, then enabled them again. Deep verification at {name} reports the "
            f"audit log {audit.get('status')} from seq {audit.get('first_bad_seq')} and the raw data "
            f"{raw.get('status')} for tape {', '.join(short(i) for i in bad_ids) or 'none'}."
        )
        findings.expect(seq is not None and audit.get("first_bad_seq") == seq, "the audit seq is not named")
        findings.expect(submission is not None and submission in bad_ids, "the edited tape is not named")
        findings.show(f"{self._bank} deep verification: POST /v1/integrity/verify, then GET /v1/integrity")
        first_bad = audit.get("first_bad_seq")
        findings.facts.update(
            {
                "audit_seq": seq,
                "raw_submission": submission,
                "audit_first_bad_seq": first_bad if isinstance(first_bad, int) else None,
            }
        )

    def _part_c(self, context: DemoContext, findings: Findings) -> None:
        context.doubles[REGISTRY].tamper({"mode": "REWRITE_HISTORY", "seq": REWRITTEN_SEQ})
        broken = []
        for bank in context.banks:
            client = context.client(bank)
            client.sync(context.officer(bank))
            chain = _section(client.integrity(context.analyst(bank)), "registry_chain")
            failures = chain.get("failures")
            reasons = (
                [f for f in failures if isinstance(f, dict) and f.get("failure_reason") in CHAIN_FAILURES]
                if isinstance(failures, list)
                else []
            )
            if reasons:
                broken.append(
                    f"{context.banks[bank].name} {reasons[-1].get('failure_reason')} at seq "
                    f"{reasons[-1].get('first_bad_event_seq')}"
                )
        findings.say(
            f"(c) The registry double rewrote ledger event {REWRITTEN_SEQ} and signed a new checkpoint over "
            f"the new head. After a sync every bank's integrity is BROKEN: {'; '.join(broken) or 'none'}. "
            "Each bank names the first event after the checkpoint it last verified, the first one that no "
            "longer links to the head it holds."
        )
        findings.expect(len(broken) == len(context.banks), "not every bank reports the broken chain")
        self._late_release(context, findings)

    def _late_release(self, context: DemoContext, findings: Findings) -> None:
        target = self._release_loan()
        if target is None:
            findings.expect(False, "there is no locked loan to release")
            return
        facility_id, loan_id = target
        items_before = context.registry_items(self._bank)
        body = {"facility_id": facility_id, "loan_ids": [loan_id], "as_of_date": context.today().isoformat()}
        answer = context.client(self._bank).release(context.officer(self._bank), body)
        submission_id = str(answer.document.get("submission_id"))
        tape = context.driver.follow(self._bank, submission_id, OFFICER) if answer.ok else {}
        sent = context.registry_items(self._bank) - items_before
        findings.say(
            f"A release instruction created afterwards at {context.banks[self._bank].name} ended "
            f"{tape.get('status')} with {tape.get('failure_code')}, and the registry received {sent} items "
            "from it."
        )
        findings.expect(tape.get("failure_code") == HALTED, "the late release did not fail as halted")
        findings.expect(sent == 0, "the late release sent items")
        findings.show(f"release tape {short(submission_id)}: GET /v1/tapes/{{id}}")
