// The Facilities screen shows each facility as the bank returned it (SPEC 7 scene 1;
// SPEC_DECISIONS 78, 85), and a role without the screen makes no call (SPEC_DECISIONS 75).
import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import FacilitiesPage from "@/app/(bank)/facilities/page";
import { formatBps, formatCents, isUuid } from "@/lib/format";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, TOKEN } from "./signed-in";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/facilities",
}));

const FACILITIES = example("facilities.response.json") as {
  items: { loan_counts: Record<string, number> }[];
};

describe("facilities screen", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("asks the session bank and shows every field and count as returned", async () => {
    const odd = structuredClone(FACILITIES);
    // Counts that do not add up to anything: the screen must show them, not fix them.
    odd.items[0]!.loan_counts = { PENDING: 7, HELD_LOCAL: 13, LOCKED: 2, CONFLICT: 1, RELEASED: 5 };
    const { calls } = renderSignedIn(<FacilitiesPage />, "ANALYST", (_r, url) =>
      url.pathname === "/v1/facilities" ? json(odd) : notFound(),
    );

    const row = await screen.findByTestId("data-table-row");
    expect(calls()).toEqual([
      expect.objectContaining({
        url: `${HARBOR}/v1/facilities?limit=50&offset=0`,
        authorization: `Bearer ${TOKEN}`,
      }),
    ]);
    const cells = within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent);
    expect(cells).toEqual([
      "NORTHGATE-SUMMIT",
      "Summit Auto Warehouse Line",
      "Summit Auto Finance LLC",
      "ACTIVE",
      "$75,000,000.00",
      "85.00%",
      "7",
      "13",
      "2",
      "1",
      "5",
      "$48,712.30",
    ]);
    expect(screen.getByTestId("list-total")).toHaveTextContent("1");
  });

  it("shows the empty sentence when the bank has no facility", async () => {
    renderSignedIn(<FacilitiesPage />, "CREDIT_OFFICER", () =>
      json({ items: [], total: 0, limit: 50, offset: 0 }),
    );
    expect(await screen.findByTestId("empty-state")).toHaveTextContent(
      "This bank has no facilities.",
    );
  });

  it("shows a 403 as its code and no data", async () => {
    const body = { error: { code: "FORBIDDEN", message: "Not allowed.", request_id: "r-403" } };
    renderSignedIn(<FacilitiesPage />, "ANALYST", () => json(body, 403));
    expect(await screen.findByTestId("error-code")).toHaveTextContent("FORBIDDEN");
    expect(screen.queryByTestId("data-table")).toBeNull();
  });

  it("is not available to ADMIN, which makes no facilities call", async () => {
    const { calls } = renderSignedIn(<FacilitiesPage />, "ADMIN", () => json(FACILITIES));
    expect(await screen.findByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });
});

describe("display formatting", () => {
  it("writes cents and basis points without changing the value", () => {
    expect(formatCents(0)).toBe("$0.00");
    expect(formatCents(5)).toBe("$0.05");
    expect(formatCents(123456789012345)).toBe("$1,234,567,890,123.45");
    expect(formatBps(8500)).toBe("85.00%");
    expect(formatBps(5)).toBe("0.05%");
    expect(formatBps(10000)).toBe("100.00%");
  });

  it("accepts only a UUID as a URL id", () => {
    expect(isUuid("a998c317-4917-56ec-a147-64f2358618ad")).toBe(true);
    expect(isUuid("1HGCM82633A004352")).toBe(false);
    expect(isUuid("../v1/loans")).toBe(false);
    expect(isUuid(null)).toBe(false);
  });
});
