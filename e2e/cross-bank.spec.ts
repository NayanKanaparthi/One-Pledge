// A Bank B login cannot read Bank A's loans or alerts (SPEC 9; SPEC_DECISIONS 30; RUBRIC RC-10). A
// Harbor loan id and a Harbor alert id are read from Harbor's own tables; a Northgate login opening
// either URL sees the bank's NOT_FOUND and no loan or alert field.
import { expect, test } from "@playwright/test";

import { expectNoAxeViolations } from "./helpers/axe";
import { linkIds, openLogin, openScreen } from "./helpers/console";
import { ensureAt } from "./helpers/stack";

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  test.setTimeout(15 * 60 * 1000);
  ensureAt("S10");
});

test("a Northgate login cannot open a Harbor loan or a Harbor alert", async ({ browser }) => {
  const harbor = await openLogin(browser, "HARBOR", "analyst");
  await openScreen(harbor, "Loans");
  const loans = harbor.getByRole("table", { name: "Loans" });
  await expect(loans.getByTestId("data-table-row").first()).toBeVisible();
  await expectNoAxeViolations(harbor, "Harbor loans");
  const loanIds = await linkIds(loans, "loan-link");
  await openScreen(harbor, "Alerts");
  const alerts = harbor.getByRole("table", { name: "Alerts" });
  await expect(alerts.getByTestId("data-table-row").first()).toBeVisible();
  await expectNoAxeViolations(harbor, "Harbor alerts");
  const alertIds = await linkIds(alerts, "alert-link");
  expect(loanIds.length, "Harbor lists loans").toBeGreaterThan(0);
  expect(alertIds.length, "Harbor lists alerts").toBeGreaterThan(0);

  // Harbor itself can open both, so a not-found below is about the other bank's login.
  await harbor.goto(`/loans/${loanIds[0]}`);
  await expect(harbor.getByTestId("loan-vin")).toBeVisible();
  await expect(harbor.getByTestId("lineage-step").first()).toBeVisible();
  await expectNoAxeViolations(harbor, "Harbor loan lineage");
  await harbor.goto(`/alerts/${alertIds[0]}`);
  await expect(harbor.getByTestId("alert-role")).toBeVisible();
  await expectNoAxeViolations(harbor, "Harbor alert detail");
  await harbor.context().close();

  const northgate = await openLogin(browser, "NORTHGATE", "analyst");
  await northgate.goto(`/loans/${loanIds[0]}`);
  await expect(northgate.getByTestId("error-state")).toBeVisible();
  await expect(northgate.getByTestId("error-code")).toHaveText("NOT_FOUND");
  await expect(northgate.getByTestId("loan-vin")).toHaveCount(0);
  await expect(northgate.getByTestId("lineage-step")).toHaveCount(0);
  await expectNoAxeViolations(northgate, "Harbor loan URL as Northgate");

  await northgate.goto(`/alerts/${alertIds[0]}`);
  await expect(northgate.getByTestId("error-state")).toBeVisible();
  await expect(northgate.getByTestId("error-code")).toHaveText("NOT_FOUND");
  await expect(northgate.getByTestId("alert-role")).toHaveCount(0);
  await expect(northgate.getByTestId("match-kind")).toHaveCount(0);
  await expectNoAxeViolations(northgate, "Harbor alert URL as Northgate");
  await northgate.context().close();
});
