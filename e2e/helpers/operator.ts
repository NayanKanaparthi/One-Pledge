// The operator's console-only sign-in (SPEC 8.1; SPEC_DECISIONS 20, 104). The password is read from
// infra/.env.stack and never printed.
import { expect, type Page } from "@playwright/test";

import { stackEnv } from "./env";

export async function operatorSignIn(page: Page): Promise<void> {
  await page.goto("/operator");
  await page.getByTestId("operator-password").fill(stackEnv("OPERATOR_PASSWORD"));
  await page.getByTestId("operator-sign-in").click();
  await expect(page.getByTestId("operator-sign-out")).toBeVisible();
  await expect(page.getByTestId("ledger-count")).toBeVisible({ timeout: 120_000 });
}
