// Scene 4, disguised copy (SPEC 7; RUBRIC SC-04 and RC-02): S09, uploaded by Calder's analyst
// (SPEC_DECISIONS 11). "Likely match", with the fields that agreed and a plain-words explanation:
// one alert with match_kind LIKELY and match_basis ASSET and one LIKELY with FIELDS, each listing
// the fields that agreed and showing explanation_text (SPEC_DECISIONS 38).
import { expect, test, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import {
  cellTexts,
  linkIds,
  listTotal,
  openLogin,
  openScreen,
  uploaderOf,
  uploadStep,
  waitCompleted,
} from "./helpers/console";
import { step } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S08");
});

/** The first alert, over every page of the list, with this match kind and basis. */
async function findAlert(page: Page, kind: string, basis: string): Promise<string | undefined> {
  await openScreen(page, "Alerts");
  const table = page.getByRole("table", { name: "Alerts" });
  for (;;) {
    await expect(table.getByTestId("data-table-row").first()).toBeVisible();
    const kinds = await cellTexts(table, "alert-match-kind");
    const bases = await cellTexts(table, "alert-match-basis");
    const ids = await linkIds(table, "alert-link");
    const index = kinds.findIndex((k, i) => k === kind && bases[i] === basis);
    if (index >= 0) return ids[index];
    const next = page.getByRole("button", { name: "Next" });
    if (await next.isDisabled()) return undefined;
    const range = await page.getByTestId("pager-range").textContent();
    await next.click();
    await expect(page.getByTestId("pager-range")).not.toHaveText(range ?? "");
  }
}

test("S09: a LIKELY alert by ASSET and a LIKELY alert by FIELDS, each with the fields that agreed", async ({
  browser,
}) => {
  const s = step("S09");
  expect(s.bank).toBe("CALDER");
  const calder = await openLogin(browser, s.bank, uploaderOf(s));
  await openScreen(calder, "Alerts");
  const empty = calder.getByTestId("empty-state");
  const table = calder.getByRole("table", { name: "Alerts" });
  await expect(table.or(empty)).toBeVisible();
  const before = (await empty.isVisible()) ? 0 : await listTotal(calder);

  await uploadStep(calder, s);
  await waitCompleted(calder);
  await expect
    .poll(
      async () => {
        await openScreen(calder, "Alerts");
        await expect(table.or(empty)).toBeVisible();
        return (await empty.isVisible()) ? 0 : listTotal(calder);
      },
      { timeout: 120_000, intervals: [2000] },
    )
    .toBeGreaterThan(before);
  await expectNoAxeViolations(calder, "Calder alerts");

  for (const basis of ["ASSET", "FIELDS"]) {
    const alertId = await findAlert(calder, "LIKELY", basis);
    expect(alertId, `a LIKELY alert with basis ${basis}`).toBeDefined();
    await calder.goto(`/alerts/${alertId}`);
    await expect(calder.getByTestId("match-kind")).toHaveText("LIKELY");
    await expect(calder.getByTestId("match-basis")).toHaveText(basis);
    const agreed = calder.getByTestId("kinds-matched").getByRole("listitem");
    expect(await agreed.count(), `fields that agreed (${basis})`).toBeGreaterThan(0);
    for (const kind of await agreed.allTextContents()) expect(kind).toMatch(/^[A-Z][A-Z0-9_]+$/);
    await expect(calder.getByTestId("kinds-not-matched")).toBeVisible();
    await expect(calder.getByTestId("alert-explanation")).not.toBeEmpty();
    await expect(calder.getByTestId("explanation-source")).toHaveText(
      /^Written (from a template|by a model) \((TEMPLATE|MODEL)\)$/,
    );
    await expect(calder.getByTestId("alert-role")).toHaveText("CLAIMANT");
    await expectNoAxeViolations(calder, `Calder ${basis} alert`);
  }
  await calder.context().close();
});
