// Scene 2, honest pledge (SPEC 7; RUBRIC SC-02): S06 and S07, uploaded by Harbor's analyst. "All
// clean. Certificate issued. Harbor funds": the tape items show no CONFLICT, the certificate detail
// opens, and the counts summed over all the submission's certificates equal the tape counts on the
// five pairs of SPEC_DECISIONS 38. "Harbor funds" is narration (SPEC_DECISIONS 17).
import { expect, test } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import { openLogin, readNumber, uploaderOf, uploadStep, waitCompleted } from "./helpers/console";
import { step } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";

/** Certificate summary field to the tape count it must equal (SPEC_DECISIONS 38; RUBRIC SC-02). */
const PAIRS = [
  ["checked", "items_submitted"],
  ["locked", "items_locked"],
  ["held", "items_conflict"],
  ["released", "items_released"],
  ["rejected", "items_rejected"],
] as const;

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S05");
});

for (const stepId of ["S06", "S07"]) {
  test(`${stepId}: no conflict, certificate counts equal the tape counts`, async ({ browser }) => {
    const s = step(stepId);
    expect(s.kind).toBe("PLEDGE");
    const page = await openLogin(browser, s.bank, uploaderOf(s));
    await uploadStep(page, s);
    await waitCompleted(page);

    await page.getByTestId("items-link").click();
    await expect(page.getByRole("heading", { level: 1, name: "Tape row outcomes" })).toBeVisible();
    await expect(page.getByTestId("certificates-summed")).toBeVisible();

    expect(await readNumber(page.getByTestId("count-items_conflict")), "items_conflict").toBe(0);
    expect(await readNumber(page.getByTestId("outcome-CONFLICT")), "conflict outcome").toBe(0);
    expect(
      await readNumber(page.getByTestId("count-items_locked")),
      "items_locked",
    ).toBeGreaterThan(0);
    for (const [summary, count] of PAIRS) {
      const summed = await readNumber(page.getByTestId(`sum-${summary}`));
      const tape = await readNumber(page.getByTestId(`tape-${count}`));
      expect(summed, `${summary} summed against ${count}`).toBe(tape);
    }
    const rows = page.getByRole("table", { name: "Row outcomes" });
    await expect(rows.getByTestId("data-table-row").first()).toBeVisible();
    await expectNoAxeViolations(page, `row outcomes of ${stepId}`);

    await rows.getByTestId("item-certificate").first().click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByTestId("certificate-verified")).toHaveText(/^VERIFIED, /);
    await expect(page.getByTestId("certificate-signature")).not.toBeEmpty();
    await expect(page.getByTestId("certificate-body")).not.toBeEmpty();
    await expectNoAxeViolations(page, `certificate of ${stepId}`);
    await page.context().close();
  });
}
