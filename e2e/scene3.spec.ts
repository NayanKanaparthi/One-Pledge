// Scene 3, double pledge (SPEC 7; RUBRIC SC-03 and RC-01): S08, uploaded by Northgate's analyst.
// "An alert on both banks' screens, each about its own loan. Neither names the other bank": Harbor's
// and Northgate's alert lists both grow; for one shared loan, found by its VIN through each bank's
// own screens (SPEC_DECISIONS 118), Harbor's alert is HOLDER and Northgate's is CLAIMANT, and
// neither alert page contains the other bank's name, member id or loan id.
import { expect, test, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import {
  bankLabel,
  cellTexts,
  linkIds,
  listTotal,
  openLogin,
  openScreen,
  uploaderOf,
  uploadStep,
  waitCompleted,
} from "./helpers/console";
import { rootEnv } from "./helpers/env";
import { step, type BankCode } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S07");
});

async function alertsTotal(page: Page): Promise<number> {
  await openScreen(page, "Alerts");
  const table = page.getByRole("table", { name: "Alerts" });
  const empty = page.getByTestId("empty-state");
  await expect(table.or(empty)).toBeVisible();
  return (await empty.isVisible()) ? 0 : listTotal(page);
}

async function pageText(page: Page): Promise<string> {
  return page.evaluate(() => document.body.innerText);
}

/** No word of the other bank on this page: its name, its member id, its loan id. */
function expectNothingOf(text: string, other: BankCode, otherLoanId: string, where: string): void {
  const lower = text.toLowerCase();
  expect(lower.includes(bankLabel(other).toLowerCase()), `${where} names ${other}`).toBe(false);
  const memberId = rootEnv(`BANK_${other}_MEMBER_ID`).toLowerCase();
  expect(lower.includes(memberId), `${where} holds ${other}'s member id`).toBe(false);
  expect(lower.includes(otherLoanId.toLowerCase()), `${where} holds ${other}'s loan id`).toBe(
    false,
  );
}

test("S08: an alert at both banks, each on its own loan, neither naming the other", async ({
  browser,
}) => {
  const s = step("S08");
  expect(s.bank).toBe("NORTHGATE");
  const northgate = await openLogin(browser, "NORTHGATE", uploaderOf(s));
  const harbor = await openLogin(browser, "HARBOR", "analyst");
  const northgateBefore = await alertsTotal(northgate);
  const harborBefore = await alertsTotal(harbor);

  await uploadStep(northgate, s);
  await waitCompleted(northgate);

  // The bank's worker pulls the registry's alerts after the tape completes; wait until both lists grow.
  await expect
    .poll(() => alertsTotal(northgate), { timeout: 120_000, intervals: [2000] })
    .toBeGreaterThan(northgateBefore);
  await expect
    .poll(() => alertsTotal(harbor), { timeout: 120_000, intervals: [2000] })
    .toBeGreaterThan(harborBefore);

  await alertsTotal(northgate);
  const northgateTable = northgate.getByRole("table", { name: "Alerts" });
  expect(new Set(await cellTexts(northgateTable, "alert-role"))).toEqual(new Set(["CLAIMANT"]));
  await expectNoAxeViolations(northgate, "Northgate alerts");
  await alertsTotal(harbor);
  expect(
    new Set(await cellTexts(harbor.getByRole("table", { name: "Alerts" }), "alert-role")),
  ).toEqual(new Set(["HOLDER"]));

  // One shared loan: Northgate's alert, its loan's VIN, then Harbor's loan with that VIN and its alert.
  const candidates = (await linkIds(northgateTable, "alert-link")).slice(0, 10);
  let pair:
    | { northgateAlert: string; northgateLoan: string; harborAlert: string; harborLoan: string }
    | undefined;
  for (const alertId of candidates) {
    await northgate.goto(`/alerts/${alertId}`);
    const northgateLoan = ((await northgate.getByTestId("alert-loan").textContent()) ?? "").trim();
    await northgate.goto(`/loans/${northgateLoan}`);
    const vin = ((await northgate.getByTestId("loan-vin").textContent()) ?? "").trim();
    expect(vin).toMatch(/^[A-HJ-NPR-Z0-9]{17}$/);

    await openScreen(harbor, "Loans");
    await harbor.getByTestId("search-vin").fill(vin);
    await harbor.getByTestId("search-submit").click();
    await expect(harbor.getByTestId("search-summary")).toBeVisible();
    const found = await linkIds(harbor.getByRole("table", { name: "Search results" }), "loan-link");
    if (found.length !== 1) continue;
    await harbor.goto(`/loans/${found[0]}`);
    await expect(harbor.getByTestId("loan-vin")).toHaveText(vin);
    const alertLinks = harbor.getByTestId("loan-alert-list").getByRole("link");
    if ((await alertLinks.count()) === 0) continue;
    const harborAlert = (await alertLinks.first().getAttribute("href"))!.split("/").pop()!;
    pair = { northgateAlert: alertId, northgateLoan, harborAlert, harborLoan: found[0]! };
    break;
  }
  expect(pair, "a Northgate alert whose VIN is a Harbor loan with an alert").toBeDefined();
  const { northgateAlert, northgateLoan, harborAlert, harborLoan } = pair!;

  await harbor.goto(`/alerts/${harborAlert}`);
  await expect(harbor.getByTestId("alert-role")).toHaveText("HOLDER");
  await expect(harbor.getByTestId("alert-loan")).toHaveText(harborLoan);
  expectNothingOf(await pageText(harbor), "NORTHGATE", northgateLoan, "Harbor's alert page");
  await expectNoAxeViolations(harbor, "Harbor alert detail");

  await northgate.goto(`/alerts/${northgateAlert}`);
  await expect(northgate.getByTestId("alert-role")).toHaveText("CLAIMANT");
  await expect(northgate.getByTestId("alert-loan")).toHaveText(northgateLoan);
  expectNothingOf(await pageText(northgate), "HARBOR", harborLoan, "Northgate's alert page");
  await expectNoAxeViolations(northgate, "Northgate alert detail");

  // The analyst's review action: START_REVIEW only (roles.ts); the bank answers REVIEWING.
  await expect(northgate.getByTestId("alert-status")).toHaveText("NEW");
  await northgate.getByTestId("start-review").click();
  await expect(northgate.getByTestId("alert-status")).toHaveText("REVIEWING");
  await expect(northgate.getByTestId("position-form")).toHaveCount(0);
  expectNothingOf(
    await pageText(northgate),
    "HARBOR",
    harborLoan,
    "Northgate's reviewed alert page",
  );

  await northgate.context().close();
  await harbor.context().close();
});
