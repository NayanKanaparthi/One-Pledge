"""Scenes 1 and 2 of the demo: a bank joins with its back book; an honest pledge is certified (SPEC 20.5)."""

from __future__ import annotations

from collections.abc import Sequence

from onepledge_evaluation.demo.context import DemoContext
from onepledge_evaluation.demo.narrative import plural, short
from onepledge_evaluation.demo.scene import Findings, Scene
from onepledge_evaluation.replay.bank_api import Document
from onepledge_evaluation.replay.driver import StepRecord

COMPLETED = "COMPLETED"
# The certificate summary of SPEC 13.6 against the tape counts of the contract.
SUMMARY_COUNTS = {
    "checked": "items_submitted",
    "locked": "items_locked",
    "held": "items_conflict",
    "released": "items_released",
    "rejected": "items_rejected",
}


def certificates(context: DemoContext, record: StepRecord) -> list[Document]:
    """The certificates of one replayed step."""
    bank = record.step.bank_code
    return context.client(bank).certificates(context.analyst(bank), record.submission_id)


def summary_total(documents: Sequence[Document], name: str) -> int:
    """One summary count added over several certificates of a tape."""
    total = 0
    for document in documents:
        summary = document.get("summary")
        value = summary.get(name) if isinstance(summary, dict) else None
        total += value if isinstance(value, int) else 0
    return total


def chain(context: DemoContext, bank: str) -> tuple[str, int, int]:
    """The registry chain section of a bank's integrity report: status, checkpoints verified, last seq."""
    section = context.client(bank).integrity(context.analyst(bank)).get("registry_chain")
    if not isinstance(section, dict):
        return "MISSING", 0, 0
    last = section.get("last_verified")
    seq = last.get("checkpoint_seq") if isinstance(last, dict) else 0
    verified = section.get("checkpoints_verified")
    return (
        str(section.get("status")),
        verified if isinstance(verified, int) else 0,
        seq if isinstance(seq, int) else 0,
    )


class SceneOneBackBook(Scene):
    """Scene 1: each bank joins and loads the loans it already holds."""

    number = 1
    title = "A bank joins and loads its back book"

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Per bank: rows, review list, locks, conflicts, certificates and the first checkpoint."""
        records = [context.records[step] for step in self.steps(context)]
        for bank in dict.fromkeys(record.step.bank_code for record in records):
            mine = [record for record in records if record.step.bank_code == bank]
            total = {
                name: sum(r.counts.get(name, 0) for r in mine)
                for name in ("rows", "rows_rejected", "items_locked", "items_conflict")
            }
            certs = [document for record in mine for document in certificates(context, record)]
            verified = sum(1 for document in certs if document.get("verified") is True)
            status, checkpoints, seq = chain(context, bank)
            tapes = plural(len(mine), "back book tape")
            findings.say(
                f"{context.banks[bank].name} loaded {tapes} with {total['rows']:,} rows: "
                f"{total['rows_rejected']:,} went to the review list, {total['items_locked']:,} loans were "
                f"locked and {total['items_conflict']:,} conflicts were found at onboarding; it verified "
                f"{verified:,} of {len(certs):,} certificates and {checkpoints:,} checkpoints, and its "
                f"registry chain is {status}."
            )
            findings.facts[bank] = {
                **total,
                "certificates": len(certs),
                "certificates_verified": verified,
                "checkpoints_verified": checkpoints,
                "registry_chain": status,
            }
            findings.expect(all(r.status == COMPLETED for r in mine), f"a tape of {bank} did not complete")
            findings.expect(
                bool(certs) and verified == len(certs), f"a certificate of {bank} is not verified"
            )
            findings.expect(status == "OK", f"the registry chain of {bank} is {status}")
            findings.show(f"{bank} first verified checkpoint at seq {seq:,}: GET /v1/integrity")
        findings.say(
            "Every Lakeside row counts as fixed because cleaning removes the separator from every Lakeside "
            "borrower reference; that is the lender's format, not bad data."
        )
        for record in records:
            findings.show(
                f"{record.step.step_id} {record.step.bank_code} tape {short(record.submission_id)} "
                f"(file SHA-256 {short(record.file_sha256)}): GET /v1/tapes/{{id}}"
            )


class SceneTwoHonestPledge(Scene):
    """Scene 2: an honest pledge goes through and the bank gets a signed certificate."""

    number = 2
    title = "An honest pledge gets a signed certificate"

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """The first step locks every row; its certificate is signed, verified and agrees with the tape."""
        records = [context.records[step] for step in self.steps(context)]
        if not records:
            findings.expect(False, "the data set has no steps for this scene")
            return
        first = records[0]
        counts = first.counts
        certs = certificates(context, first)
        name = context.banks[first.step.bank_code].name
        locked, conflicts = counts.get("items_locked", 0), counts.get("items_conflict", 0)
        findings.say(
            f"{name} pledged {counts.get('rows', 0):,} new loans in step {first.step.step_id}: "
            f"{locked:,} were locked, with {conflicts:,} conflicts and {counts.get('loans_held_local', 0):,} "
            "held loans."
        )
        for document in certs:
            certificate = short(str(document.get("certificate_id")))
            verified = "verified" if document.get("verified") is True else "not verified"
            findings.say(
                f"The registry signed certificate {certificate} at ledger position "
                f"{document.get('as_of_seq')} with key {document.get('signing_key_id')}, and the bank "
                f"checked the signature itself: {verified}."
            )
            findings.show(f"certificate {certificate}: GET /v1/certificates/{{id}}")
        for record in records[1:]:
            locked = record.counts.get("items_locked", 0)
            findings.say(f"Step {record.step.step_id} locked {locked:,} more loans the same way.")
        findings.expect(counts.get("items_conflict", 0) == 0, "the honest pledge has conflicts")
        findings.expect(counts.get("loans_held_local", 0) == 0, "the honest pledge has held loans")
        findings.expect(
            bool(certs) and all(d.get("verified") is True for d in certs), "a certificate is not verified"
        )
        for name, count in SUMMARY_COUNTS.items():
            findings.expect(
                summary_total(certs, name) == counts.get(count, -1),
                f"certificate summary {name} differs from the tape's {count}",
            )
        findings.facts.update({"counts": dict(counts.items()), "certificates": len(certs)})
        findings.show(f"{first.step.step_id} tape {short(first.submission_id)}: GET /v1/tapes/{{id}}/items")
