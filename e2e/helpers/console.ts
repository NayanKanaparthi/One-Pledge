// Page steps shared by the scene specs, with role and test-id selectors only (SPEC_DECISIONS 30).
// Each bank login lives in one browser tab's sessionStorage (SPEC_DECISIONS 16), so a spec opens one
// page per login and keeps using it. Every helper that opens a page runs axe on it once it shows its
// data (SPEC_DECISIONS 40, 116).
import { expect, type Browser, type Locator, type Page } from "@playwright/test";

import { expectNoAxeViolations } from "./axe";
import { rootEnv } from "./env";
import type { BankCode, Step } from "./manifest";
import { enterSecret } from "./secret";

export type BankRole = "analyst" | "officer" | "admin";

const LABELS: Record<BankCode, string> = {
  HARBOR: "Harbor",
  NORTHGATE: "Northgate",
  CALDER: "Calder",
};
export const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/;

/** The bank's display word, as the console's login form and shell name it. */
export function bankLabel(bank: BankCode): string {
  return LABELS[bank];
}

export function emailFor(bank: BankCode, role: BankRole): string {
  return `${role}@${bank.toLowerCase()}.example`;
}

/** The step's uploader login (manifest `uploader_role`). */
export function uploaderOf(step: Step): BankRole {
  return step.uploaderRole === "CREDIT_OFFICER" ? "officer" : "analyst";
}

/**
 * Signs in on the console's login page and lands on the bank's home page. The password comes from
 * .env and is entered without being printed or stored in the report (SPEC_DECISIONS 120).
 */
export async function signIn(page: Page, bank: BankCode, role: BankRole): Promise<void> {
  await page.goto("/login");
  await expect(page.getByTestId("login-form")).toBeVisible();
  await expectNoAxeViolations(page, "login");
  await page.getByTestId(`login-bank-${bank}`).check();
  await page.getByTestId("login-email").fill(emailFor(bank, role));
  await enterSecret(page.getByTestId("login-password"), rootEnv("DEMO_USER_PASSWORD"));
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByTestId("shell-context")).toContainText(emailFor(bank, role));
  await page.waitForURL((url) => url.pathname === "/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expectNoAxeViolations(page, `${bankLabel(bank)} home`);
}

/** A new browser context and tab signed in as that bank login. */
export async function openLogin(browser: Browser, bank: BankCode, role: BankRole): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await signIn(page, bank, role);
  return page;
}

/**
 * Opens a screen from the main navigation, as a person would. On that screen already, a link click
 * would not fetch again, so the page is reloaded instead (the tab keeps its sessionStorage login).
 */
export async function openScreen(page: Page, label: string): Promise<void> {
  const link = page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: label });
  const href = await link.getAttribute("href");
  if (href !== null && new URL(page.url()).pathname === href) {
    await page.reload();
  } else {
    await link.click();
    if (href !== null) await page.waitForURL((url) => url.pathname === href);
  }
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
}

/**
 * Uploads a manifest step from the Tapes screen. Facility and kind are always chosen: the form has
 * no default (SPEC_DECISIONS 96). Returns the submission id from the progress page's URL.
 */
export async function uploadStep(page: Page, step: Step): Promise<string> {
  await fillUpload(page, step);
  return submitUpload(page);
}

/** Waits on the progress page until the bank reports COMPLETED; FAILED fails at once. */
export async function waitCompleted(page: Page): Promise<void> {
  const status = page.getByTestId("tape-status");
  await expect
    .poll(async () => ((await status.isVisible()) ? ((await status.textContent()) ?? "") : ""), {
      timeout: 5 * 60 * 1000,
      intervals: [1000],
    })
    .toMatch(/COMPLETED|FAILED/);
  await expect(status).toContainText("COMPLETED");
  await expectNoAxeViolations(page, "tape progress");
}

/** A number the page shows under a test id, read as an integer. */
export async function readNumber(locator: Locator): Promise<number> {
  const text = ((await locator.textContent()) ?? "").trim();
  expect(text, "a whole number on screen").toMatch(/^\d+$/);
  return Number(text);
}

/** The text of one test-id cell in every row of a table, in row order. Reads the rows on screen now. */
export async function cellTexts(table: Locator, testId: string): Promise<string[]> {
  const rows = table.getByTestId("data-table-row");
  const out: string[] = [];
  for (let i = 0; i < (await rows.count()); i += 1) {
    out.push(((await rows.nth(i).getByTestId(testId).textContent()) ?? "").trim());
  }
  return out;
}

/** The ids in the hrefs of one link test id in a table, in row order. Reads the rows on screen now. */
export async function linkIds(table: Locator, testId: string): Promise<string[]> {
  const links = table.getByTestId(testId);
  const out: string[] = [];
  for (let i = 0; i < (await links.count()); i += 1) {
    out.push((await links.nth(i).getAttribute("href"))!.split("/").pop()!);
  }
  return out;
}

/** The list total under the table's pager. */
export async function listTotal(page: Page): Promise<number> {
  return readNumber(page.getByTestId("list-total"));
}

/** The text of one column, found by its header, in every row of a table on screen now. */
export async function columnTexts(table: Locator, header: string): Promise<string[]> {
  const headers = await table.getByRole("columnheader").allTextContents();
  const index = headers.findIndex((h) => h.trim() === header);
  expect(index, `column ${header}`).toBeGreaterThanOrEqual(0);
  const rows = table.getByTestId("data-table-row");
  const out: string[] = [];
  for (let i = 0; i < (await rows.count()); i += 1) {
    out.push(((await rows.nth(i).getByRole("cell").nth(index).textContent()) ?? "").trim());
  }
  return out;
}

/** Reads every page of a paged table with Next, one `read` and one axe run per page, in order. */
export async function allPages<T>(
  page: Page,
  table: Locator,
  read: () => Promise<T[]>,
): Promise<T[]> {
  const out: T[] = [];
  for (let number = 1; ; number += 1) {
    await expect(table.getByTestId("data-table-row").first()).toBeVisible();
    await expectNoAxeViolations(page, `page ${number} of a list`);
    out.push(...(await read()));
    const next = page.getByRole("button", { name: "Next" });
    if (await next.isDisabled()) return out;
    const range = await page.getByTestId("pager-range").textContent();
    await next.click();
    await expect(page.getByTestId("pager-range")).not.toHaveText(range ?? "");
  }
}

/** VIN and state of every loan in the Loans table, over all its pages. */
export async function loansByVin(page: Page): Promise<{ vin: string; state: string }[]> {
  const table = page.getByRole("table", { name: "Loans" });
  return allPages(page, table, async () => {
    const vins = await columnTexts(table, "VIN");
    const states = await cellTexts(table, "loan-state");
    return vins.map((vin, i) => ({ vin, state: states[i]! }));
  });
}

/** Searches the Loans screen by VIN lines (POST body) and returns VIN and state of each loan found. */
export async function searchVins(
  page: Page,
  vins: string[],
): Promise<{ vin: string; state: string }[]> {
  await openScreen(page, "Loans");
  await page.getByTestId("search-vin").fill(vins.join("\n"));
  await page.getByTestId("search-submit").click();
  await expect(page.getByTestId("search-summary")).toBeVisible({ timeout: 300_000 });
  await expectNoAxeViolations(page, "Loans search results");
  const table = page.getByRole("table", { name: "Search results" });
  if ((await table.count()) === 0) return [];
  const found = await columnTexts(table, "VIN");
  const states = await cellTexts(table, "loan-state");
  return found.map((vin, i) => ({ vin, state: states[i]! }));
}

/** Fills the upload form for a step without pressing Upload (scene 8 presses both at once). */
export async function fillUpload(page: Page, step: Step): Promise<void> {
  await openScreen(page, "Tapes");
  await expect(page.getByTestId("upload-facility")).toBeVisible();
  await expectNoAxeViolations(page, "Tapes");
  const facility = page.getByTestId("upload-facility");
  const option = facility.getByRole("option", { name: new RegExp(`^${step.facilityCode},`) });
  await expect(option).toHaveCount(1);
  await facility.selectOption(await option.getAttribute("value"));
  await page.getByTestId("upload-kind").selectOption(step.kind);
  await page.getByTestId("upload-date").fill(step.asOfDate);
  await page.getByTestId("upload-file").setInputFiles(step.file);
  await expect(page.getByTestId("upload-submit")).toBeEnabled();
}

/** Presses Upload on a filled form and returns the submission id from the progress page's URL. */
export async function submitUpload(page: Page): Promise<string> {
  await page.getByTestId("upload-submit").click();
  await page.waitForURL(new RegExp(`/tapes/${UUID.source}$`));
  return new URL(page.url()).pathname.split("/").pop()!;
}

/** Alert total of the bank's Alerts screen, 0 when the list is empty. */
export async function alertTotal(page: Page): Promise<number> {
  await openScreen(page, "Alerts");
  const table = page.getByRole("table", { name: "Alerts" });
  const empty = page.getByTestId("empty-state");
  await expect(table.or(empty)).toBeVisible();
  await expectNoAxeViolations(page, "Alerts");
  return (await empty.isVisible()) ? 0 : listTotal(page);
}
