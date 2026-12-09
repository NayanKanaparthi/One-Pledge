// Scene 1, joining (SPEC 7; RUBRIC SC-01): S01 to S05, each uploaded by its bank's analyst from the
// console. "Loans move through clean, check, scramble, lock. A signed certificate appears": the
// progress screen shows each stage reached in order, ends COMPLETED, and lists a certificate the
// bank verified.
import { expect, test } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import { openLogin, openScreen, uploaderOf, uploadStep, waitCompleted } from "./helpers/console";
import { step } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";

const STAGES = ["RECEIVED", "CLEANED", "CHECKED", "TOKENIZED", "SUBMITTED", "COMPLETED"] as const;

// A failed step skips the later ones, so no later upload lands on a half-built state.
test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("start");
});

for (const stepId of ["S01", "S02", "S03", "S04", "S05"]) {
  test(`${stepId}: stages reached in order, certificate listed`, async ({ browser }) => {
    const s = step(stepId);
    expect(s.kind).toBe("BACK_BOOK");
    const page = await openLogin(browser, s.bank, uploaderOf(s));

    await openScreen(page, "Facilities");
    await expectNoAxeViolations(page, "Facilities");

    await uploadStep(page, s);
    await waitCompleted(page);

    const times: string[] = [];
    for (const status of STAGES) {
      const stage = page.getByTestId(`stage-${status}`);
      await expect(stage).toHaveAttribute("data-reached", "yes");
      const at = /\d{4}-\d{2}-\d{2}T[0-9:.]+(Z|[+-]\d{2}:\d{2})/.exec(
        (await stage.textContent()) ?? "",
      );
      expect(at, `${status} has a time`).not.toBeNull();
      times.push(at![0]);
    }
    const parsed = times.map((t) => Date.parse(t));
    for (const value of parsed) expect(Number.isNaN(value), "a stage time").toBe(false);
    expect(parsed, "stage times in order").toEqual([...parsed].sort((a, b) => a - b));

    const certificates = page.getByRole("table", { name: "Certificates" });
    await expect(certificates.getByTestId("data-table-row").first()).toBeVisible();
    const verified = certificates.getByTestId("certificate-verified");
    await expect(verified.first()).toBeVisible();
    expect(await verified.count(), "certificates with a verified cell").toBeGreaterThan(0);
    for (let i = 0; i < (await verified.count()); i += 1) {
      await expect(verified.nth(i)).toHaveText(/^VERIFIED, /);
    }
    await expectNoAxeViolations(page, `progress of ${stepId}`);
    await page.context().close();
  });
}
