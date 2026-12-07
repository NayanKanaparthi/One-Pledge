// The operator's console-only sign-in (SPEC 8.1; SPEC_DECISIONS 20, 104). The password is read from
// infra/.env.stack, never printed and never stored in the report (SPEC_DECISIONS 120).
import { expect, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./axe";
import { stackEnv } from "./env";
import { enterSecret } from "./secret";

export async function operatorSignIn(page: Page): Promise<void> {
  await page.goto("/operator");
  await expect(page.getByTestId("operator-password")).toBeVisible();
  await expectNoAxeViolations(page, "operator sign-in");
  await enterSecret(page.getByTestId("operator-password"), stackEnv("OPERATOR_PASSWORD"));
  await page.getByTestId("operator-sign-in").click();
  await expect(page.getByTestId("operator-sign-out")).toBeVisible();
  await expect(page.getByTestId("ledger-count")).toBeVisible({ timeout: 120_000 });
}
