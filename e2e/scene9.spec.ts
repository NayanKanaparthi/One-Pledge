// Scene 9, tamper (SPEC 7, 8.2; RUBRIC SC-09 and RC-08; SPEC_DECISIONS 6, 7, 126). The database
// refuses UPDATE and DELETE on the ledger for both registry roles (tamper-try.sh). A superuser's
// forced edit (tamper-force.sh, on the demo registry, decision 7) makes the bank's verify fail, and
// the Auditor screen marks the seq the script printed. After reset.sh, verify is OK again. Scene 9
// is last: it edits the ledger and ends with a reset, which also ends every bank session.
import { expect, test, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import { openLogin, openScreen } from "./helpers/console";
import { ensureAt, runScript } from "./helpers/stack";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S15");
});

/** Presses Verify and waits for the bank's answer, so the report shown is the new one. */
async function verify(page: Page): Promise<void> {
  await openScreen(page, "Auditor");
  await expect(page.getByTestId("integrity-status")).toBeVisible();
  await expectNoAxeViolations(page, "Auditor before Verify");
  const [answer] = await Promise.all([
    page.waitForResponse(
      (r) =>
        r.request().method() === "POST" && new URL(r.url()).pathname === "/v1/integrity/verify",
      { timeout: 120_000 },
    ),
    page.getByTestId("verify-integrity").click(),
  ]);
  expect(answer.status(), "verify answered").toBe(200);
  await expect(page.getByTestId("verify-integrity")).toHaveText("Verify now");
}

test("the ledger refuses edits; a forced edit fails verify at its seq; reset makes it OK", async ({
  browser,
}) => {
  test.setTimeout(15 * 60 * 1000);
  const tried = runScript("tamper-try.sh");
  expect(tried.code, `tamper-try.sh output:\n${tried.output}`).toBe(0);
  expect(tried.output.match(/^tamper-try: {3}refused$/gm) ?? []).toHaveLength(4);
  expect(tried.output).toContain("4 of 4 attempts were refused");

  const forced = runScript("tamper-force.sh");
  expect(forced.code, `tamper-force.sh output:\n${forced.output}`).toBe(0);
  const match = /forced edit: ledger seq (\d+) payload_hash set to 64 zeros/.exec(forced.output);
  expect(match, "tamper-force.sh printed the seq it changed").not.toBeNull();
  const seq = match![1]!;

  const auditor = await openLogin(browser, "HARBOR", "admin");
  await verify(auditor);
  await expect(auditor.getByTestId("chain-status")).toContainText("BROKEN", { timeout: 120_000 });
  await expect(auditor.getByTestId("failure-first-bad-seq").first()).toHaveText(seq);
  const marked = auditor.getByTestId("bad-event-row");
  await expect(marked).toHaveCount(1);
  await expect(marked.getByTestId("header-seq")).toHaveText(seq);
  await expect(marked).toHaveAttribute("aria-current", "true");
  await expectNoAxeViolations(auditor, "Auditor after the forced edit");
  await auditor.context().close();

  const reset = runScript("reset.sh");
  expect(reset.code, `reset.sh output:\n${reset.output}`).toBe(0);

  // The reset recreated the bank databases, so the auditor signs in again.
  const again = await openLogin(browser, "HARBOR", "admin");
  await verify(again);
  await expect(again.getByTestId("no-break")).toBeVisible({ timeout: 120_000 });
  await expect(again.getByTestId("chain-status")).toContainText("OK");
  await expect(again.getByTestId("bad-event-row")).toHaveCount(0);
  await expectNoAxeViolations(again, "Auditor after reset");
  await again.context().close();
});
