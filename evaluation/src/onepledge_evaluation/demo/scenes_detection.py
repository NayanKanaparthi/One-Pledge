"""Scenes 3, 4 and 5 of the demo: a copy at a second bank, a disguised copy, an invented loan (SPEC 20.5)."""

from __future__ import annotations

from collections import Counter

from onepledge_evaluation.demo.context import DemoContext
from onepledge_evaluation.demo.narrative import short
from onepledge_evaluation.demo.scene import Findings, Scene
from onepledge_evaluation.replay.bank_api import Document
from onepledge_evaluation.runtime.topology import KEY_HOLDER_1, KEY_HOLDER_2
from onepledge_evaluation.scorecard.answer_key import RowExpectation
from onepledge_evaluation.scorecard.observation import ObservedRow
from onepledge_evaluation.scorecard.render_documents import Json

CONFLICT, EXACT, HELD_LOCAL, REJECTED = "CONFLICT", "EXACT", "HELD_LOCAL", "REJECTED"
ESCALATED, CONFIRMED = "ESCALATED", "CONFIRMED"
ELEMENTS_PER_LOAN = 8  # eight token kinds per loan (SPEC 9.2)
ROUTES = {
    "asset": "caught by the registry on the car (amount or date changed)",
    "fields": "caught by the registry on field agreement (VIN altered inside the title window)",
    "cleaning": "stopped in cleaning (check digit)",
    "local": "held by local checks (no title, or contract mismatch)",
}


def expected_route(expected: RowExpectation) -> str | None:
    """The route of SPEC 20.5 scene 4 an expectation names, or None for a row that is not a copy."""
    if expected.outcome == CONFLICT:
        return "fields" if expected.match_basis == "FIELDS" else "asset"
    if expected.outcome == REJECTED:
        return "cleaning"
    if expected.outcome == HELD_LOCAL:
        return "local"
    return None


def observed_route(row: ObservedRow | None) -> str:
    """The route a row took, observed."""
    if row is None:
        return "not reported"
    if row.outcome == CONFLICT and row.registry is not None:
        return "fields" if row.registry.match_basis == "FIELDS" else "asset"
    return {REJECTED: "cleaning", HELD_LOCAL: "local"}.get(row.outcome, row.outcome.lower())


def leaks(context: DemoContext, bank: str, alerts: list[Document]) -> int:
    """Alerts of `bank` that contain another bank's code, name or member id."""
    others = context.other_identities(bank)
    return sum(1 for alert in alerts if any(name in str(alert).lower() for name in others))


class SceneThreeSecondBank(Scene):
    """Scene 3: the cheating lender sends the same loans to a second bank."""

    number = 3
    title = "The same loans go to a second bank"

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Conflicts at the second bank, holder alerts at the first, and one case confirmed by both."""
        step = self.steps(context)[0]
        claimant = context.records[step].step.bank_code
        rows = {row.row_number: row for row in context.items(step)}
        conflicts = [
            r
            for r in rows.values()
            if r.outcome == CONFLICT and r.registry and r.registry.match_kind == EXACT
        ]
        cases = {str(r.registry.case_id) for r in conflicts if r.registry is not None}
        alerts = {bank: context.alerts(bank) for bank in context.banks}
        claims = [
            a for a in alerts[claimant] if a.get("role") == "CLAIMANT" and a.get("registry_case_id") in cases
        ]
        holds = [
            (bank, a)
            for bank in context.banks
            if bank != claimant
            for a in alerts[bank]
            if a.get("role") == "HOLDER" and a.get("registry_case_id") in cases
        ]
        expected = sum(
            1
            for case in context.cases()
            for row in case.rows
            if row.ref.step_id == step
            and row.expected.outcome == CONFLICT
            and row.expected.match_kind == EXACT
        )
        holder = holds[0][0] if holds else ""
        findings.say(
            f"{context.banks[claimant].name} found {len(conflicts):,} exact conflicts in step {step}; the "
            f"answer key planted {expected:,} exact copies there."
        )
        findings.say(
            f"{context.banks[holder].name if holder else 'No bank'} received {len(holds):,} HOLDER alerts on "
            f"its own loans for the same cases, and {context.banks[claimant].name} {len(claims):,} CLAIMANT "
            "alerts. Neither alert names the other bank."
        )
        for label, alert in (
            ("Holder", holds[0][1] if holds else None),
            ("Claimant", claims[0] if claims else None),
        ):
            if alert is not None:
                findings.say(f"{label} explanation: {alert.get('explanation_text')}")
        leaked = sum(leaks(context, bank, items) for bank, items in alerts.items())
        findings.expect(
            len(claims) == expected and len(holds) == expected, "alert counts differ from the key"
        )
        findings.expect(leaked == 0, f"{leaked} alerts name another bank")
        if claims and holds:
            self._confirm(context, findings, (claimant, claims[0]), holds[0])
        else:
            findings.expect(False, "there is no case to confirm")

    @staticmethod
    def _confirm(
        context: DemoContext, findings: Findings, claim: tuple[str, Document], hold: tuple[str, Document]
    ) -> None:
        for bank, alert in (claim, hold):
            alert_id = str(alert.get("alert_id"))
            client = context.client(bank)
            client.review(context.analyst(bank), alert_id, {"action": "START_REVIEW"})
            client.review(
                context.officer(bank),
                alert_id,
                {"action": "SUBMIT_POSITION", "position": "CONFIRMED_DOUBLE_PLEDGE"},
            )
        context.driver.sync_all()
        statuses = []
        for bank, alert in (claim, hold):
            after = next((a for a in context.alerts(bank) if a.get("alert_id") == alert.get("alert_id")), {})
            statuses.append((bank, str(after.get("status")), str(after.get("case_status"))))
            findings.show(f"{bank} alert {short(str(alert.get('alert_id')))}: GET /v1/alerts/{{id}}")
        case_id = str(claim[1].get("registry_case_id"))
        findings.say(
            f"For case {short(case_id)} each bank started a review and its credit officer recorded "
            f"CONFIRMED_DOUBLE_PLEDGE; after a sync the alerts are "
            f"{' and '.join(f'{status} ({case}) at {bank}' for bank, status, case in statuses)}."
        )
        findings.expect(
            all(s == ESCALATED and c == CONFIRMED for _, s, c in statuses), "the case is not escalated"
        )


class SceneFourDisguisedCopy(Scene):
    """Scene 4: a disguised copy is still caught."""

    number = 4
    title = "A disguised copy is still caught"

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Every disguised copy of the step by the route that caught it, against the key."""
        step = self.steps(context)[0]
        rows = {row.row_number: row for row in context.items(step)}
        expected: Counter[str] = Counter()
        observed: Counter[str] = Counter()
        for case in context.cases():
            for row in case.rows:
                route = expected_route(row.expected) if row.ref.step_id == step else None
                if route is not None:
                    expected[route] += 1
                    observed[observed_route(rows.get(row.ref.row_number))] += 1
        bank = context.records[step].step.bank_code
        findings.say(
            f"{context.banks[bank].name} received {sum(expected.values()):,} disguised copies in step "
            f"{step}, each caught on one of four routes:"
        )
        for route, text in ROUTES.items():
            findings.say(f"{observed[route]:,} {text} (answer key {expected[route]:,}).")
        findings.expect(observed == expected, "the routes differ from the answer key")
        findings.facts.update({"expected": dict(expected.items()), "observed": dict(observed.items())})
        findings.show(f"{step} tape {short(context.records[step].submission_id)}: GET /v1/tapes/{{id}}/items")


class SceneFiveInventedLoan(Scene):
    """Scene 5: an invented loan is stopped inside the bank and nothing about it leaves."""

    number = 5
    title = "An invented loan is stopped inside the bank"

    def __init__(self) -> None:
        self._items_before = 0
        self._elements_before = (0, 0)

    def prepare(self, context: DemoContext, findings: Findings) -> None:
        """The registry and key holder counters of the bank before its tape."""
        bank = context.manifest.step(self.steps(context)[0]).bank_code
        self._items_before = context.registry_items(bank)
        self._elements_before = context.holder_elements(bank)
        findings.facts["before"] = {
            "registry_items": self._items_before,
            "holder_elements": list(self._elements_before),
        }

    def measure(self, context: DemoContext, findings: Findings) -> None:
        """Held loans by failed check, one lineage, and the traffic counters before and after."""
        step = self.steps(context)[0]
        record = context.records[step]
        bank = record.step.bank_code
        held = [row for row in context.items(step) if row.outcome == HELD_LOCAL]
        by_check = Counter(check for row in held for check in row.failed_checks)
        items = context.registry_items(bank) - self._items_before
        after = context.holder_elements(bank)
        elements = [after[index] - self._elements_before[index] for index in range(len(after))]
        submitted = record.counts.get("items_submitted", 0)
        findings.say(
            f"{context.banks[bank].name} held {len(held):,} loans of step {step} inside the bank: "
            + ", ".join(f"{count:,} failed {check}" for check, count in sorted(by_check.items()))
            + "."
        )
        codes = sum(self._codes(context, bank, str(row.loan_id)) for row in held)
        findings.say(
            f"The registry received {items:,} items from the bank for this tape, exactly the "
            f"{submitted:,} loans submitted; key holder 1 evaluated {elements[0]:,} elements and key "
            f"holder 2 {elements[1]:,}, {ELEMENTS_PER_LOAN} per tokenised loan. "
            f"The {len(held):,} held loans have {codes:,} codes."
        )
        if held:
            self._show_lineage(context, findings, bank, held[0])
        findings.expect(items == submitted, f"registry items grew by {items}, not {submitted}")
        for holder, grown in zip((KEY_HOLDER_1, KEY_HOLDER_2), elements, strict=True):
            findings.expect(grown == ELEMENTS_PER_LOAN * submitted, f"{holder} elements grew by {grown}")
        findings.expect(codes == 0, "a held loan has codes")
        grown_elements: list[Json] = [*elements]
        findings.facts.update(
            {
                "held": len(held),
                "registry_items": items,
                "holder_elements": grown_elements,
                "items_submitted": submitted,
            }
        )
        findings.show(f"{step} tape {short(record.submission_id)}: GET /v1/tapes/{{id}}/items")
        findings.show("registry and key holder counters: GET /_test/stats on the doubles")

    def _codes(self, context: DemoContext, bank: str, loan_id: str) -> int:
        tokens = self._lineage(context, bank, loan_id).get("tokens")
        return len(tokens) if isinstance(tokens, list) else 0

    @staticmethod
    def _lineage(context: DemoContext, bank: str, loan_id: str) -> Document:
        return context.client(bank).lineage(context.analyst(bank), loan_id)

    def _show_lineage(self, context: DemoContext, findings: Findings, bank: str, row: ObservedRow) -> None:
        lineage = self._lineage(context, bank, str(row.loan_id))
        steps = lineage.get("steps")
        checks = (
            steps[-1].get("checks", [])
            if isinstance(steps, list) and steps and isinstance(steps[-1], dict)
            else []
        )
        results = ", ".join(
            f"{c.get('check_type')} {c.get('result')} {c.get('reason_code')}"
            for c in checks
            if isinstance(c, dict)
        )
        findings.say(f"The lineage of held loan {short(str(row.loan_id))} shows its four checks: {results}.")
        findings.show(f"held loan {short(str(row.loan_id))}: GET /v1/loans/{{id}}/lineage")
