// Scene 8, race (SPEC 7; RUBRIC SC-08; SPEC_DECISIONS 5, 125). Harbor's and Calder's analysts, in
// two browser contexts, fill their upload forms for S14 and S15 and press Upload at the same moment.
// "Exactly one lock, one conflict": for every loan both tapes carry, one bank shows LOCKED and the
// other CONFLICT. Which bank wins is the registry's, so the test does not assert it.
import { expect, test } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import {
  fillUpload,
  loansByVin,
  openLogin,
  submitUpload,
  uploaderOf,
  waitCompleted,
} from "./helpers/console";
import { step } from "./helpers/manifest";
import { ensureAt } from "./helpers/stack";

test.describe.configure({ mode: "serial" });

// After scene 7's console release the S11 file is not on the stack, so the state check for S13
// fails and the stack is reset and replayed to S13 before the race (SPEC_DECISIONS 122).
test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S13");
});

test("S14 and S15 at the same moment: one LOCKED and one CONFLICT per shared loan", async ({
  browser,
}) => {
  const first = step("S14");
  const second = step("S15");
  expect(new Set([first.bank, second.bank])).toEqual(new Set(["HARBOR", "CALDER"]));
  const a = await openLogin(browser, first.bank, uploaderOf(first));
  const b = await openLogin(browser, second.bank, uploaderOf(second));
  await fillUpload(a, first);
  await fillUpload(b, second);

  const [idA, idB] = await Promise.all([submitUpload(a), submitUpload(b)]);
  await Promise.all([waitCompleted(a), waitCompleted(b)]);

  await a.goto(`/loans?submission=${idA}`);
  await b.goto(`/loans?submission=${idB}`);
  await expect(a.getByTestId("filter-submission")).toBeVisible();
  await expect(b.getByTestId("filter-submission")).toBeVisible();
  const loansA = await loansByVin(a);
  const loansB = await loansByVin(b);
  const statesB = new Map(loansB.map((l) => [l.vin, l.state]));
  const shared = loansA.filter((l) => statesB.has(l.vin));
  expect(shared.length, "loans both tapes carry").toBeGreaterThan(0);
  for (const { vin, state } of shared) {
    expect([state, statesB.get(vin)!].sort(), `${vin}: one lock, one conflict`).toEqual([
      "CONFLICT",
      "LOCKED",
    ]);
  }

  await a.goto(`/tapes/${idA}/items`);
  await expect(a.getByTestId("count-items_locked")).toBeVisible();
  await expect(a.getByRole("table", { name: "Row outcomes" })).toBeVisible();
  await expectNoAxeViolations(a, `${first.stepId} row outcomes`);
  await a.context().close();
  await b.context().close();
});
