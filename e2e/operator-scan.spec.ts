// The operator login sees codes only (SPEC 9; SPEC_DECISIONS 30, 123; RUBRIC RC-10): the operator
// page's text and every response body from the console's /api/registry/ routes hold no VIN pattern
// (17 characters of [A-HJ-NPR-Z0-9] standing alone), no VIN string of the scene 3 tape (S08) and no
// S08 amount in decimal form.
import { expect, test, type Response } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import { step } from "./helpers/manifest";
import { operatorSignIn } from "./helpers/operator";
import { ensureAt } from "./helpers/stack";
import { tapeAmounts, tapeVins, VIN_TOKEN } from "./helpers/tape";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S10");
});

test("operator page and /api/registry/ responses hold no VIN and no S08 amount", async ({
  page,
}) => {
  const amounts = tapeAmounts(step("S08").file);
  const vins = tapeVins(step("S08").file);
  expect(amounts.length, "amounts read from the S08 tape").toBeGreaterThan(0);

  const bodies: { path: string; text: Promise<string> }[] = [];
  page.on("response", (response: Response) => {
    const url = new URL(response.url());
    if (url.pathname.startsWith("/api/registry/")) {
      bodies.push({ path: url.pathname, text: response.text() });
    }
  });

  await operatorSignIn(page);
  await expect(page.getByTestId("checkpoint")).toBeVisible();
  const pageText = await page.evaluate(() => document.body.innerText);
  const scanned = [
    { path: "page text", text: pageText },
    ...(await Promise.all(bodies.map(async (b) => ({ path: b.path, text: await b.text })))),
  ];
  expect(scanned.map((s) => s.path)).toContain("/api/registry/ledger");
  expect(scanned.map((s) => s.path)).toContain("/api/registry/checkpoint");

  for (const { path, text } of scanned) {
    expect(text.length, `${path} has a body`).toBeGreaterThan(0);
    expect(VIN_TOKEN.exec(text)?.[0], `a VIN pattern in ${path}`).toBeUndefined();
    const vin = vins.find((v) => text.includes(v));
    expect(vin, `an S08 VIN in ${path}`).toBeUndefined();
    const amount = amounts.find((a) => text.includes(a));
    expect(amount, `an S08 amount in ${path}`).toBeUndefined();
  }
  await expectNoAxeViolations(page, "operator screen");
});
