// The signed-in home (design Home; SPEC_DECISIONS 154): facility cards, the newest tapes and the
// alert total, each exactly as the bank returned it, each card only for a role roles.ts lets see
// that screen, and each loan count linking to the Loans screen for that facility and state.
import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import HomePage from "@/app/(bank)/page";
import { formatCents } from "@/lib/format";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/" }));

type Facility = {
  facility_id: string;
  code: string;
  locked_balance_cents: number;
  loan_counts: Record<string, number>;
};
const FACILITIES = example("facilities.response.json") as { items: Facility[] };
const TAPES = example("tapes.response.json") as { items: { file_name: string }[] };
const ALERTS = example("alerts.response.json") as { total: number };

const bank: Handler = (_request, url) => {
  if (url.pathname === "/v1/facilities") return json(FACILITIES);
  if (url.pathname === "/v1/tapes") return json(TAPES);
  if (url.pathname === "/v1/alerts") return json({ ...ALERTS, total: 37 });
  return notFound();
};

describe("bank home", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows facilities, tapes and the alert total as returned, with counts linking to loans", async () => {
    const { calls } = renderSignedIn(<HomePage />, "ANALYST", bank);
    expect(await screen.findByTestId("alert-count")).toHaveTextContent("37");
    const first = FACILITIES.items[0]!;
    const card = (await screen.findByText(first.code)).closest("article")!;
    expect(card).toHaveTextContent(formatCents(first.locked_balance_cents));
    const locked = within(card).getByRole("link", {
      name: `${first.loan_counts.LOCKED} LOCKED loans in ${first.code}`,
    });
    expect(locked).toHaveAttribute("href", `/loans?facility=${first.facility_id}&state=LOCKED`);
    expect(screen.getAllByTestId("tape-link")[0]).toHaveTextContent(TAPES.items[0]!.file_name);
    expect(new Set(calls().map((c) => new URL(c.url).pathname))).toEqual(
      new Set(["/v1/facilities", "/v1/tapes", "/v1/alerts"]),
    );
    expect(calls().every((c) => c.url.startsWith(`${HARBOR}/v1/`))).toBe(true);
  });

  it("gives ADMIN the way to the Auditor and asks the bank for no loan data", async () => {
    const { calls } = renderSignedIn(<HomePage />, "ADMIN", bank);
    expect(await screen.findByRole("link", { name: "Open the auditor" })).toHaveAttribute(
      "href",
      "/auditor",
    );
    expect(screen.queryByTestId("alert-count")).toBeNull();
    expect(calls()).toEqual([]);
  });
});
