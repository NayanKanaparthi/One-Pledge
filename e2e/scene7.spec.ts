// Scene 7, release (SPEC 7; RUBRIC SC-07 and RC-05). Harbor's credit officer finds the S11 loans by
// their VINs, selects them and releases them from the Loans screen (SPEC_DECISIONS 4, 22, 97, 98);
// Northgate uploads S12 and Harbor uploads S13. "Locked for Northgate with no alert": every released
// car is RELEASED at Harbor; each car on the S12 tape is LOCKED again at Northgate and each car on
// the S13 tape is LOCKED again at Harbor; and the alert totals of all three banks are unchanged from
// before the release (SPEC_DECISIONS 124).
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
  // Which released car each pledge tape carries again (RUBRIC RC-05): every car on exactly one.
  const onS12 = new Set(tapeVins(northgatePledge.file));
  const onS13 = new Set(tapeVins(harborPledge.file));
  const toNorthgate = vins.filter((vin) => onS12.has(vin));
  const toHarbor = vins.filter((vin) => onS13.has(vin));
  expect(toNorthgate.length, "released cars on the S12 tape").toBeGreaterThan(0);
  expect(toHarbor.length, "released cars on the S13 tape").toBeGreaterThan(0);
  expect(
    vins.filter((vin) => onS12.has(vin) === onS13.has(vin)),
    "released cars on both pledge tapes or on neither",
  ).toEqual([]);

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
  await expectNoAxeViolations(officer, "Loans search results");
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
  // The confirm step repeats the count before anything is sent (SPEC_DECISIONS 135).
  await expect(officer.getByTestId("release-confirm-step")).toContainText(
    `Release ${vins.length} loans from`,
  );
  await expectNoAxeViolations(officer, "Loans with the release confirm step");
  await officer.getByTestId("release-confirm").click();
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

  // Each released car: RELEASED at Harbor; LOCKED at Northgate if S12 carries it, at Harbor if S13.
  const atHarbor = await searchVins(harbor, vins);
  const atNorthgate = await searchVins(northgate, vins);
  const statesOf = (found: { vin: string; state: string }[], vin: string) =>
    found.filter((l) => l.vin === vin).map((l) => l.state);
  for (const vin of vins) {
    expect(statesOf(atHarbor, vin), `${vin} released at Harbor`).toContain("RELEASED");
  }
  for (const vin of toNorthgate) {
    expect(statesOf(atNorthgate, vin), `${vin} (S12) locked at Northgate`).toContain("LOCKED");
  }
  for (const vin of toHarbor) {
    expect(statesOf(atHarbor, vin), `${vin} (S13) locked again at Harbor`).toContain("LOCKED");
  }

  // No new alert anywhere, watched for 20 seconds after the last tape completed.
  for (let i = 0; i < 10; i += 1) {
    expect(await totals([officer, northgate, calder]), "alert totals unchanged").toEqual(before);
    await officer.waitForTimeout(2000);
  }

  for (const p of [officer, northgate, calder, harbor]) await p.context().close();
});
