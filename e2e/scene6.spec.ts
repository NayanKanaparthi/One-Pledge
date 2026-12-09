// Scene 6, what OnePledge sees (SPEC 7, 8.1; RUBRIC SC-06): the operator signs in to the console and
// sees the registry's latest checkpoint and its ledger. "Codes only. The search finds nothing": a VIN
// from the scene 3 tape (S08) gives 0 hits, while an event type the ledger holds gives hits, so the
// search itself works. The page and response scan is operator-scan.spec.ts.
import { expect, test } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import { step } from "./helpers/manifest";
import { operatorSignIn } from "./helpers/operator";
import { ensureAt } from "./helpers/stack";
import { tapeVins, VIN_PATTERN } from "./helpers/tape";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S10");
});

test("the operator sees codes only, and a scene 3 VIN finds nothing", async ({ page }) => {
  const vin = tapeVins(step("S08").file).find((v) => new RegExp(`^${VIN_PATTERN.source}$`).test(v));
  expect(vin, "a well-formed VIN on the S08 tape").toBeDefined();

  await operatorSignIn(page);
  await expect(page.getByTestId("checkpoint")).toBeVisible();
  await expect(page.getByTestId("checkpoint")).toContainText(/\d/);
  await expect(page.getByTestId("ledger-count")).toHaveText(
    /^(\d+) events fetched, up to head seq (\d+)\.$/,
  );
  const [, fetched, head] = /^(\d+) events fetched, up to head seq (\d+)\.$/.exec(
    (await page.getByTestId("ledger-count").textContent()) ?? "",
  )!;
  expect(Number(fetched), "every event up to head seq").toBe(Number(head));
  await expect(page.getByTestId("event-seq").first()).toBeVisible();
  await expectNoAxeViolations(page, "operator screen");

  await page.getByTestId("ledger-search").fill(vin!);
  await expect(page.getByTestId("ledger-hits")).toHaveText(
    `0 of ${fetched} events contain the typed text.`,
  );
  await expect(page.getByTestId("event-seq")).toHaveCount(0);

  await page.getByTestId("ledger-search").fill("LOCK_ACQUIRED");
  await expect(page.getByTestId("ledger-hits")).toHaveText(
    new RegExp(`^[1-9]\\d* of ${fetched} events contain the typed text\\.$`),
  );
  await expect(page.getByTestId("event-type").first()).toHaveText("LOCK_ACQUIRED");
  await expectNoAxeViolations(page, "operator search");
});
