// WP16 screenshots (SPEC_DECISIONS 138): the tape progress, alert detail and Auditor pages with
// real stack data, and the operator ledger in a 900px window. Run after infra/scripts/reset.sh, replay-to.sh S10 and tamper-force.sh:
//
//   SHOT_LABEL=after npx playwright test -c shots.config.ts
//
// Images go to e2e/shots-out/<label>/ (git-ignored). Axe runs on each page after its capture.
import path from "node:path";

import { expect, test, type Page } from "@playwright/test";

import {
  allPages,
  cellTexts,
  linkIds,
  openLogin,
  openScreen,
  uploaderOf,
} from "../helpers/console";
import { expectNoAxeViolations } from "../helpers/axe";
import { step } from "../helpers/manifest";
import { operatorSignIn } from "../helpers/operator";

const LABEL = process.env.SHOT_LABEL ?? "shots";
const OUT = path.join(import.meta.dirname, "..", "shots-out", LABEL);

/** A screenshot (the full page unless told otherwise), then axe on the same page. */
async function capture(page: Page, name: string, fullPage = true): Promise<void> {
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage });
  await expectNoAxeViolations(page, name);
}

test.describe.configure({ mode: "serial" });

test("tape progress, S01", async ({ browser }) => {
  const s = step("S01");
  const page = await openLogin(browser, s.bank, uploaderOf(s));
  await openScreen(page, "Tapes");
  const table = page.getByRole("table", { name: "Tape submissions" });
  const link = table.getByTestId("tape-link").filter({ hasText: path.basename(s.file) });
  await link.first().click();
  await page.waitForURL((url) => /^\/tapes\/[0-9a-f-]{36}$/.test(url.pathname));
  await expect(page.getByTestId("tape-status")).toContainText("COMPLETED");
  await capture(page, "1-tape-progress");
  await page.context().close();
});

test("alert detail, a LIKELY match at Calder", async ({ browser }) => {
  const s = step("S09");
  const page = await openLogin(browser, s.bank, uploaderOf(s));
  await openScreen(page, "Alerts");
  const table = page.getByRole("table", { name: "Alerts" });
  const alerts = await allPages(page, table, async () => {
    const kinds = await cellTexts(table, "alert-match-kind");
    const ids = await linkIds(table, "alert-link");
    return ids.map((id, i) => ({ id, kind: kinds[i] }));
  });
  const likely = alerts.find((a) => a.kind === "LIKELY");
  expect(likely, "a LIKELY alert").toBeDefined();
  await page.goto(`/alerts/${likely!.id}`);
  await expect(page.getByTestId("match-kind")).toHaveText("LIKELY");
  await capture(page, "2-alert-likely");
  await page.context().close();
});

test("Auditor after Verify, the marked break", async ({ browser }) => {
  const page = await openLogin(browser, "HARBOR", "admin");
  await openScreen(page, "Auditor");
  await page.getByTestId("verify-integrity").click();
  await expect(page.getByTestId("chain-status")).toContainText("BROKEN", { timeout: 120_000 });
  await expect(page.getByTestId("verify-integrity")).toHaveText("Verify now");
  await expect(page.getByTestId("bad-event-row")).toHaveCount(1);
  await capture(page, "3-auditor-break");
  await page.context().close();
});

test("operator ledger in a narrow window: hashes cut in the middle, the table scrolls", async ({
  browser,
}) => {
  const context = await browser.newContext({ viewport: { width: 900, height: 900 } });
  const page = await context.newPage();
  await operatorSignIn(page);
  await expect(page.getByTestId("event-seq").first()).toBeVisible();
  await capture(page, "4-operator-narrow", false);
  await context.close();
});
