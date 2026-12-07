// Scene 7, release (SPEC 7; RUBRIC SC-07 and RC-05). Harbor's credit officer finds the S11 loans by
// their VINs, selects them and releases them from the Loans screen (SPEC_DECISIONS 4, 22, 97, 98);
// Northgate uploads S12 and Harbor uploads S13. "Locked for Northgate with no alert": every released
// car is RELEASED at Harbor and LOCKED again at Northgate (S12) or Harbor (S13), and the alert totals
// of all three banks are unchanged from before the release (SPEC_DECISIONS 124).
import { expect, test, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import {
  alertTotal,
  openLogin,
  openScreen,
  readNumber,
  searchVins,
  UUID,
  uploaderOf,
  uploadStep,
  waitCompleted,
} from "./helpers/console";
import { step } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";
import { tapeVins } from "./helpers/tape";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S10");
});

async function totals(pages: Page[]): Promise<number[]> {
  const out: number[] = [];
  for (const p of pages) out.push(await alertTotal(p));
  return out;
}

test("S11 to S13: released loans lock again elsewhere with no new alert", async ({ browser }) => {
  const release = step("S11");
  const northgatePledge = step("S12");
  const harborPledge = step("S13");
  expect([release.bank, release.kind, release.uploaderRole]).toEqual([
    "HARBOR",
    "RELEASE",
    "CREDIT_OFFICER",
  ]);
  const vins = tapeVins(release.file);
  expect(vins.length, "VINs on the release list").toBeGreaterThan(0);

  const officer = await openLogin(browser, "HARBOR", "officer");
  const northgate = await openLogin(browser, northgatePledge.bank, uploaderOf(northgatePledge));
  const calder = await openLogin(browser, "CALDER", "analyst");
  const before = await totals([officer, northgate, calder]);

  // The officer pastes the release list's VIN column, selects all found and releases them.
  await openScreen(officer, "Loans");
  await officer.getByTestId("search-vin").fill(vins.join("\n"));
  await officer.getByTestId("search-submit").click();
  await expect(officer.getByTestId("search-summary")).toHaveText(
    `${vins.length} loans found, 0 searches found no loan.`,
    { timeout: 300_000 },
  );
  await officer.getByTestId("select-results").click();
  await expect(officer.getByTestId("selected-count")).toContainText(
    `${vins.length} loans selected.`,
  );
  const facility = officer.getByTestId("release-facility");
  const option = facility.getByRole("option", {
    name: new RegExp(`^${release.facilityCode},`),
  });
  await facility.selectOption(await option.getAttribute("value"));
  await officer.getByTestId("release-date").fill(release.asOfDate);
  await expectNoAxeViolations(officer, "Loans with the release panel");
  await officer.getByTestId("release-submit").click();
  await officer.waitForURL(new RegExp(`/tapes/${UUID.source}$`));
  await waitCompleted(officer);
  await expect(officer.getByTestId("tape-header")).toContainText("RELEASE");
  expect(await readNumber(officer.getByTestId("count-items_released"))).toBe(vins.length);

  // The same cars, pledged again: S12 at Northgate, S13 at Harbor, with no conflict.
  await uploadStep(northgate, northgatePledge);
  await waitCompleted(northgate);
  expect(await readNumber(northgate.getByTestId("count-items_conflict"))).toBe(0);
  const harbor = await openLogin(browser, harborPledge.bank, uploaderOf(harborPledge));
  await uploadStep(harbor, harborPledge);
  await waitCompleted(harbor);
  expect(await readNumber(harbor.getByTestId("count-items_conflict"))).toBe(0);

  // Each released car: RELEASED at Harbor, and LOCKED again at Northgate or at Harbor.
  const atHarbor = await searchVins(harbor, vins);
  const atNorthgate = await searchVins(northgate, vins);
  for (const vin of vins) {
    const harborStates = atHarbor.filter((l) => l.vin === vin).map((l) => l.state);
    const northgateStates = atNorthgate.filter((l) => l.vin === vin).map((l) => l.state);
    expect(harborStates, `${vin} released at Harbor`).toContain("RELEASED");
    expect(
      harborStates.includes("LOCKED") || northgateStates.includes("LOCKED"),
      `${vin} locked again at Northgate or Harbor`,
    ).toBe(true);
  }
  expect(
    atNorthgate.some((l) => l.state === "LOCKED"),
    "some cars locked for Northgate",
  ).toBe(true);

  // No new alert anywhere, watched for 20 seconds after the last tape completed.
  for (let i = 0; i < 10; i += 1) {
    expect(await totals([officer, northgate, calder]), "alert totals unchanged").toEqual(before);
    await officer.waitForTimeout(2000);
  }

  for (const p of [officer, northgate, calder, harbor]) await p.context().close();
});
