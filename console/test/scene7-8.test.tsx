// Scenes 7 and 8 as the room sees them (SPEC 7; RUBRIC SC-07, SC-08; SPEC_DECISIONS 97 to 101).
// Scene 7: the release sends nothing but POST /v1/releases, and the other bank's re-pledge shows its
// rows LOCKED with no match and no conflict. Scene 8: two tabs, Harbor and Calder, each show their
// tape's loans with VIN and state, so every raced VIN reads LOCKED in one window and CONFLICT in the
// other. Every value is the bank's; each tab reads only its own bank.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import LoansPage from "@/app/(bank)/loans/page";
import TapeItemsPage from "@/app/(bank)/tapes/[submissionId]/items/page";

import { example, json } from "./fake-bank";
import { CALDER, HARBOR, NORTHGATE, notFound, renderSignedIn, type Handler } from "./signed-in";

const query = { value: "" };
const params = { submissionId: "" };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/loans",
  useSearchParams: () => new URLSearchParams(query.value),
  useParams: () => params,
}));

type Row = Record<string, unknown>;
const LOAN = (example("loans.response.json") as { items: Row[] }).items[0]!;
const TAPE = example("tape.response.json") as Row & { counts: Record<string, number> };
const FACILITIES = example("facilities.response.json");
const RELEASED = example("release.response.json") as { submission_id: string };
const S12 = "12000000-0000-4000-8000-000000000012";
const S14 = "14000000-0000-4000-8000-000000000014";
const S15 = "15000000-0000-4000-8000-000000000015";
const uuid = (prefix: string, n: number) =>
  `${prefix}000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

const page = (items: Row[]) => json({ items, total: items.length, limit: 50, offset: 0 });
const loan = (prefix: string, n: number, vin: string, state: string): Row => ({
  ...LOAN,
  loan_id: uuid(prefix, n),
  vin,
  state,
});

afterEach(() => {
  vi.unstubAllGlobals();
  query.value = "";
});

describe("scene 7: release, then a quiet re-lock", () => {
  it("sends only the release from the Harbor officer's tab: no alert or review call", async () => {
    const locked = [loan("a1", 1, "1HGCM82633A004352", "LOCKED")];
    const { calls } = renderSignedIn(<LoansPage />, "CREDIT_OFFICER", (request, url) => {
      if (url.pathname === "/v1/facilities") return json(FACILITIES);
      if (url.pathname === "/v1/loans") return page(locked);
      if (url.pathname === "/v1/releases") return json(RELEASED, 202);
      return notFound();
    });
    await settle();
    fireEvent.click(screen.getByTestId("select-shown"));
    fireEvent.change(screen.getByTestId("release-facility"), {
      target: { value: "e8ed64fc-a2ab-5f75-b8b6-81385d74ce5f" },
    });
    fireEvent.change(screen.getByTestId("release-date"), { target: { value: "2026-11-12" } });
    fireEvent.click(screen.getByTestId("release-submit"));
    fireEvent.click(screen.getByTestId("release-confirm"));
    await settle();
    const paths = calls().map((c) => `${c.method} ${new URL(c.url).pathname}`);
    expect(new Set(paths)).toEqual(
      new Set(["GET /v1/facilities", "GET /v1/loans", "POST /v1/releases"]),
    );
    expect(paths.filter((p) => p.startsWith("POST"))).toEqual(["POST /v1/releases"]);
    for (const call of calls()) expect(call.url.startsWith(HARBOR)).toBe(true);
    expect(router.push).toHaveBeenCalledWith(`/tapes/${RELEASED.submission_id}`);
  });

  it("shows Northgate's re-pledge rows LOCKED with no match kind and its conflict count 0", async () => {
    params.submissionId = S12;
    const rows = [1, 2, 3].map((n) => ({
      row_number: n,
      raw_id: uuid("c1", n),
      disposition: "ACCEPTED_NEW",
      loan_id: uuid("d1", n),
      loan_state: "LOCKED",
      issues: [],
      checks: [],
      registry: {
        request_id: uuid("e1", n),
        result: "LOCKED",
        match_kind: null,
        match_basis: null,
        kinds_matched: [],
        registry_case_id: null,
        certificate_id: null,
      },
    }));
    const counts = { ...TAPE.counts, items_locked: 3, items_conflict: 0, items_submitted: 3 };
    const handler: Handler = (_r, url) => {
      if (url.pathname === `/v1/tapes/${S12}`) return json({ ...TAPE, counts });
      if (url.pathname === `/v1/tapes/${S12}/items`) return page(rows);
      if (url.pathname === "/v1/certificates") return page([]);
      return notFound();
    };
    const { calls } = renderSignedIn(<TapeItemsPage />, "ANALYST", handler, "NORTHGATE");
    await settle();
    expect(screen.getByTestId("outcome-LOCKED")).toHaveTextContent("3");
    expect(screen.getByTestId("outcome-CONFLICT")).toHaveTextContent("0");
    expect(screen.getAllByTestId("item-registry").map((c) => c.textContent)).toEqual(
      Array(3).fill("LOCKED"),
    );
    for (const call of calls()) expect(call.url.startsWith(NORTHGATE)).toBe(true);
  });
});

describe("scene 8: two windows, one lock and one conflict per raced loan", () => {
  const RACED = [
    "1HGCM82633A004352",
    "2HGCM82633A004353",
    "3HGCM82633A004354",
    "4HGCM82633A004355",
  ];
  const HARBOR_ONLY = "5HGCM82633A004356";
  const harborStates = ["LOCKED", "CONFLICT", "LOCKED", "CONFLICT"];
  const other = (state: string) => (state === "LOCKED" ? "CONFLICT" : "LOCKED");

  /** Renders one bank's tab on the loans of its race tape and reads VIN to state off the screen. */
  async function readTab(bank: "HARBOR" | "CALDER", submission: string, loans: Row[]) {
    query.value = `submission=${submission}`;
    const view = renderSignedIn(
      <LoansPage />,
      "ANALYST",
      (_r, url) => {
        if (url.pathname === "/v1/facilities") return json(FACILITIES);
        if (url.pathname === "/v1/loans" && url.searchParams.get("submission_id") === submission)
          return page(loans);
        return notFound();
      },
      bank,
    );
    await settle();
    const shown = new Map(
      screen.getAllByTestId("data-table-row").map((row) => {
        const cells = within(row)
          .getAllByRole("cell")
          .map((c) => c.textContent ?? "");
        const vin = cells.find((text) => /^[A-HJ-NPR-Z0-9]{17}$/.test(text)) ?? "";
        return [vin, within(row).getByTestId("loan-state").textContent ?? ""];
      }),
    );
    const calls = view.calls();
    view.unmount();
    return { shown, calls };
  }

  it("shows, for every VIN on both tapes, LOCKED in one window and CONFLICT in the other", async () => {
    const harborLoans = [
      ...RACED.map((vin, i) => loan("a8", i, vin, harborStates[i]!)),
      loan("a8", 9, HARBOR_ONLY, "LOCKED"),
    ];
    const calderLoans = RACED.map((vin, i) => loan("c8", i, vin, other(harborStates[i]!)));
    const harbor = await readTab("HARBOR", S14, harborLoans);
    const calder = await readTab("CALDER", S15, calderLoans);

    const both = [...harbor.shown.keys()].filter((vin) => calder.shown.has(vin));
    expect(both.sort()).toEqual([...RACED].sort());
    for (const vin of both) {
      expect([harbor.shown.get(vin), calder.shown.get(vin)].sort()).toEqual(["CONFLICT", "LOCKED"]);
    }
    expect(harbor.shown.get(HARBOR_ONLY)).toBe("LOCKED");
    for (const call of harbor.calls) expect(call.url.startsWith(HARBOR)).toBe(true);
    for (const call of calder.calls) expect(call.url.startsWith(CALDER)).toBe(true);
    const loanCall = calder.calls.find((c) => new URL(c.url).pathname === "/v1/loans")!;
    expect(new URL(loanCall.url).searchParams.get("submission_id")).toBe(S15);
  });
});
