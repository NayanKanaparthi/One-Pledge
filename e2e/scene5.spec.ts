// Scene 5, invented loan (SPEC 7; RUBRIC SC-05 and RC-04): S10, uploaded by Harbor's analyst
// (SPEC_DECISIONS 11). "Loans with no title, stopped inside the bank. The registry never received
// them": the tape's items_submitted excludes loans_held_local; the loans filter HELD_LOCAL lists the
// held loans; a held loan picked by its failed TITLE_EXISTS check (SPEC_DECISIONS 95, 119) shows no
// registry request and no registry codes in its lineage.
import { expect, test, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import {
  allPages,
  cellTexts,
  linkIds,
  listTotal,
  openLogin,
  openScreen,
  readNumber,
  uploaderOf,
  uploadStep,
  waitCompleted,
} from "./helpers/console";
import { step } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S09");
});

/** Every loan id of the loans table, over all its pages, with the state cell of each. */
async function allLoans(page: Page): Promise<{ id: string; state: string }[]> {
  const table = page.getByRole("table", { name: "Loans" });
  return allPages(page, table, async () => {
    const ids = await linkIds(table, "loan-link");
    const states = await cellTexts(table, "loan-state");
    return ids.map((id, i) => ({ id, state: states[i]! }));
  });
}

/** True when this lineage holds a TITLE_EXISTS check whose result is FAIL. */
async function titleFails(page: Page): Promise<boolean> {
  const checks = page.getByTestId("lineage-check");
  await expect(checks.first()).toBeVisible();
  for (let i = 0; i < (await checks.count()); i += 1) {
    const type = (await checks.nth(i).getByTestId("check-type").textContent())?.trim();
    const result = (await checks.nth(i).getByTestId("check-result").textContent())?.trim();
    if (type === "TITLE_EXISTS" && result === "FAIL") return true;
  }
  return false;
}

test("S10: held loans stay in the bank, with a failed title check and nothing sent", async ({
  browser,
}) => {
  const s = step("S10");
  expect(s.bank).toBe("HARBOR");
  const harbor = await openLogin(browser, s.bank, uploaderOf(s));
  await uploadStep(harbor, s);
  await waitCompleted(harbor);

  await harbor.getByTestId("items-link").click();
  const accepted = await readNumber(harbor.getByTestId("count-loans_accepted"));
  const held = await readNumber(harbor.getByTestId("count-loans_held_local"));
  const submitted = await readNumber(harbor.getByTestId("count-items_submitted"));
  expect(held, "loans held in the bank").toBeGreaterThan(0);
  expect(submitted + held, "items_submitted excludes loans_held_local").toBe(accepted);
  await expectNoAxeViolations(harbor, "S10 row outcomes");

  // The tape's held loans, from the outcome summary's link.
  await harbor.getByTestId("outcome-link-HELD_LOCAL").click();
  await expect(harbor.getByTestId("filter-submission")).toBeVisible();
  await expect(harbor.getByTestId("filter-state")).toHaveValue("HELD_LOCAL");
  expect(await listTotal(harbor), "held loans of this tape").toBe(held);
  const heldLoans = await allLoans(harbor);
  expect(heldLoans).toHaveLength(held);
  expect(new Set(heldLoans.map((l) => l.state))).toEqual(new Set(["HELD_LOCAL"]));

  // The loans screen filtered by state alone, as the analyst does in the room.
  await openScreen(harbor, "Loans");
  const loans = harbor.getByRole("table", { name: "Loans" });
  await expect(loans.getByTestId("data-table-row").first()).toBeVisible();
  await expectNoAxeViolations(harbor, "Loans");
  await harbor.getByTestId("filter-state").selectOption("HELD_LOCAL");
  await expect(harbor).toHaveURL(/[?&]state=HELD_LOCAL(&|$)/);
  await expect
    .poll(async () => [...new Set(await cellTexts(loans, "loan-state"))], { timeout: 30_000 })
    .toEqual(["HELD_LOCAL"]);
  expect(await listTotal(harbor)).toBeGreaterThanOrEqual(held);
  await expectNoAxeViolations(harbor, "held loans");

  // Not every held loan lacks a title (some fail lienholder or payments), so pick by the check.
  let picked: string | undefined;
  for (const { id } of heldLoans) {
    await harbor.goto(`/loans/${id}`);
    const failed = await titleFails(harbor);
    await expectNoAxeViolations(harbor, "held loan lineage");
    if (failed) {
      picked = id;
      break;
    }
  }
  expect(picked, "a held loan whose TITLE_EXISTS check failed").toBeDefined();
  await expect(harbor.getByTestId("loan-state")).toHaveText("HELD_LOCAL");
  await expect(harbor.getByTestId("registry-request-none")).toBeVisible();
  await expect(harbor.getByTestId("registry-request")).toHaveCount(0);
  await expect(harbor.getByTestId("codes-held")).toHaveText(
    "Registry codes held by this bank for this loan: none.",
  );
  await expect(harbor.getByTestId("step-certificate")).toHaveText("none");
  await harbor.context().close();
});
