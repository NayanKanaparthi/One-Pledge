// The Alerts screen (SPEC 7 scene 3; SPEC_DECISIONS 89, 91): the bank's alerts as returned, paged,
// with no word about another bank, and the registry sync for an officer only.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import AlertsPage from "@/app/(bank)/alerts/page";
import { BANKS } from "@/config/banks";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/alerts",
}));

type Row = Record<string, unknown>;
const ALERT = example("alert.response.json") as Row;
const OTHER_MEMBER = "b22cfcf4-0e9d-5315-8781-283c4872ae4e";
const SYNC = example("registry_sync.response.json");

function alert(n: number, role: "HOLDER" | "CLAIMANT"): Row {
  return {
    ...ALERT,
    alert_id: `50000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    loan_id: `60000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    role,
  };
}

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

function page(items: Row[], total = items.length, offset = 0) {
  return json({ items, total, limit: 50, offset });
}

function main() {
  return screen.getByRole("main");
}

describe("alerts screen", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("lists the bank's alerts as returned, with role, status and case status", async () => {
    const items = [
      alert(1, "HOLDER"),
      { ...alert(2, "CLAIMANT"), status: "ESCALATED", case_status: "CONFIRMED" },
    ];
    const { calls } = renderSignedIn(<AlertsPage />, "ANALYST", () => page(items));
    await settle();
    expect(calls().map((c) => c.url)).toEqual([`${HARBOR}/v1/alerts?offset=0`]);
    const rows = screen.getAllByTestId("data-table-row");
    expect(rows.map((r) => within(r).getByTestId("alert-role").textContent)).toEqual([
      "HOLDER",
      "CLAIMANT",
    ]);
    expect(within(rows[1]!).getByTestId("alert-status")).toHaveTextContent("ESCALATED");
    expect(within(rows[1]!).getByTestId("alert-case-status")).toHaveTextContent("CONFIRMED");
    expect(within(rows[0]!).getByTestId("alert-link")).toHaveAttribute(
      "href",
      `/alerts/${items[0]!.alert_id}`,
    );
    expect(screen.getByTestId("list-total")).toHaveTextContent("2");
  });

  it.each(["HOLDER", "CLAIMANT"] as const)(
    "shows a %s alert about its own loan and names no bank and no member id",
    async (role) => {
      const leaky = {
        ...alert(1, role),
        other_bank: "Northgate Bank",
        other_member_id: OTHER_MEMBER,
        counterparty: "Calder Bank",
      };
      renderSignedIn(<AlertsPage />, "ANALYST", () => page([leaky]));
      await settle();
      const text = main().textContent!;
      for (const bank of BANKS) expect(text.toLowerCase()).not.toContain(bank.label.toLowerCase());
      expect(text).not.toContain(OTHER_MEMBER);
      expect(text).not.toContain("counterparty");
      expect(text).toContain(String(alert(1, role).loan_id));
      expect(text).toContain(role);
    },
  );

  it("pages the list and shows the total", async () => {
    const all = Array.from({ length: 120 }, (_, i) => alert(i + 1, "HOLDER"));
    const { calls } = renderSignedIn(<AlertsPage />, "ANALYST", (_r, url) => {
      const offset = Number(url.searchParams.get("offset") ?? 0);
      return page(all.slice(offset, offset + 50), all.length, offset);
    });
    await settle();
    expect(screen.getByTestId("pager-range")).toHaveTextContent("Rows 1 to 50 of 120");
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await settle();
    expect(calls().map((c) => new URL(c.url).search)).toEqual(["?offset=0", "?offset=50"]);
    expect(screen.getByTestId("pager-range")).toHaveTextContent("Rows 51 to 100 of 120");
  });

  it("shows the empty sentence and the contract error", async () => {
    renderSignedIn(<AlertsPage />, "ANALYST", () => page([]));
    await settle();
    expect(screen.getByTestId("empty-state")).toHaveTextContent("This bank has no alerts.");
  });

  it("shows the contract error when the bank refuses", async () => {
    renderSignedIn(<AlertsPage />, "ANALYST", () =>
      json({ error: { code: "FORBIDDEN", message: "Not allowed.", request_id: "r-403" } }, 403),
    );
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("FORBIDDEN");
    expect(screen.queryByTestId("alert-link")).toBeNull();
  });

  it("is not available to an auditor and requests nothing", async () => {
    const { calls } = renderSignedIn(<AlertsPage />, "ADMIN", () => notFound());
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("gives an analyst no sync button", async () => {
    renderSignedIn(<AlertsPage />, "ANALYST", () => page([alert(1, "HOLDER")]));
    await settle();
    expect(screen.queryByTestId("sync-registry")).toBeNull();
  });

  it("lets an officer sync, shows the five counts and reloads the list", async () => {
    let alerts = [alert(1, "HOLDER")];
    const handler: Handler = (request, url) => {
      if (url.pathname === "/v1/registry/sync") {
        alerts = [alert(2, "HOLDER"), ...alerts];
        return json(SYNC);
      }
      return page(alerts);
    };
    const { calls } = renderSignedIn(<AlertsPage />, "CREDIT_OFFICER", handler);
    await settle();
    expect(screen.getAllByTestId("data-table-row")).toHaveLength(1);
    fireEvent.click(screen.getByTestId("sync-registry"));
    await settle();
    expect(calls().filter((c) => c.method === "POST")).toEqual([
      expect.objectContaining({ url: `${HARBOR}/v1/registry/sync` }),
    ]);
    for (const [field, value] of [
      ["messages_processed", "3"],
      ["alerts_created", "1"],
      ["case_updates_applied", "1"],
      ["checkpoints_verified", "1"],
      ["checkpoints_failed", "0"],
    ])
      expect(screen.getByTestId(`sync-${field}`)).toHaveTextContent(value!);
    expect(screen.getAllByTestId("data-table-row")).toHaveLength(2);
  });

  it("shows the bank's error when the sync fails", async () => {
    renderSignedIn(<AlertsPage />, "CREDIT_OFFICER", (_r, url) =>
      url.pathname === "/v1/registry/sync"
        ? json(
            { error: { code: "REGISTRY_UNAVAILABLE", message: "Try later.", request_id: "r-503" } },
            503,
          )
        : page([]),
    );
    await settle();
    fireEvent.click(screen.getByTestId("sync-registry"));
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("REGISTRY_UNAVAILABLE");
    expect(screen.queryByTestId("sync-alerts_created")).toBeNull();
  });
});
