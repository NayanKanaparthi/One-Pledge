// The "How it matched" section of an alert (SPEC 7 scene 4; SPEC_DECISIONS 92): match kind, basis,
// the fields that agreed and did not, and the labelled explanation, all as the bank returned them.
import { act, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import AlertDetailPage from "@/app/(bank)/alerts/[alertId]/page";
import AlertsPage from "@/app/(bank)/alerts/page";
import { BANKS } from "@/config/banks";

import { example, json } from "./fake-bank";
import { notFound, renderSignedIn, type Handler } from "./signed-in";

const ID = "7a1e4c20-93b5-5f0a-8d2e-61c0b4d9e302";
const params = { alertId: ID };
const router = { push: vi.fn(), replace: vi.fn() };
let pathname = `/alerts/${ID}`;
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => pathname,
  useParams: () => params,
}));

type Row = Record<string, unknown>;
const BASE = example("alert.response.json") as Row;

// Scene 4's two likely alerts, shaped by registry rules B and C (`registry.yaml` "Decision rules").
const LIKELY_ASSET: Row = {
  ...BASE,
  alert_id: ID,
  role: "CLAIMANT",
  match_kind: "LIKELY",
  match_basis: "ASSET",
  kinds_matched: [
    "ASSET",
    "VIN",
    "BORROWER",
    "AMOUNT_100",
    "AMOUNT_1000",
    "DATE_DAY",
    "DATE_MONTH",
  ],
  kinds_not_matched: ["AMOUNT_EXACT"],
  explanation_text:
    "Another registry member already holds a lock on this vehicle, so this pledge was not locked. The other pledge differs on the exact original amount.",
  explanation_source: "TEMPLATE",
};
const LIKELY_FIELDS: Row = {
  ...BASE,
  alert_id: "c4f9b6a1-2d77-5e18-8b03-9a5e7f1d2c64",
  match_kind: "LIKELY",
  match_basis: "FIELDS",
  kinds_matched: ["BORROWER", "AMOUNT_EXACT", "DATE_DAY", "AMOUNT_100", "DATE_MONTH"],
  kinds_not_matched: ["ASSET", "VIN"],
  explanation_text:
    "The vehicle code differs, but the borrower, original amount and origination date agree with a loan another member holds.",
  explanation_source: "MODEL",
};

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

const serve =
  (alert: Row): Handler =>
  (_request, url) =>
    url.pathname === `/v1/alerts/${ID}` ? json(alert) : notFound();

const listText = (id: string) => screen.getByTestId(id).textContent!.replace(/\s+/g, " ").trim();
const kinds = (id: string) =>
  within(screen.getByTestId(id))
    .queryAllByRole("listitem")
    .map((li) => li.textContent);

describe("match detail", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    pathname = `/alerts/${ID}`;
  });

  it("shows a LIKELY alert with basis ASSET: kind, basis, fields that agreed and did not", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", serve(LIKELY_ASSET));
    await settle();
    expect(screen.getByRole("heading", { name: "How it matched" })).toBeInTheDocument();
    expect(screen.getByTestId("match-kind")).toHaveTextContent("LIKELY");
    expect(screen.getByTestId("match-basis")).toHaveTextContent("ASSET");
    expect(kinds("kinds-matched")).toEqual(LIKELY_ASSET.kinds_matched);
    expect(kinds("kinds-not-matched")).toEqual(["AMOUNT_EXACT"]);
    expect(screen.getByTestId("alert-explanation")).toHaveTextContent(
      String(LIKELY_ASSET.explanation_text),
    );
  });

  it("shows a LIKELY alert with basis FIELDS", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", serve({ ...LIKELY_FIELDS, alert_id: ID }));
    await settle();
    expect(screen.getByTestId("match-kind")).toHaveTextContent("LIKELY");
    expect(screen.getByTestId("match-basis")).toHaveTextContent("FIELDS");
    expect(kinds("kinds-matched")).toEqual(LIKELY_FIELDS.kinds_matched);
    expect(kinds("kinds-not-matched")).toEqual(["ASSET", "VIN"]);
    expect(screen.getByTestId("alert-explanation")).toHaveTextContent(
      String(LIKELY_FIELDS.explanation_text),
    );
  });

  it("keeps the two lists apart: a kind returned as not agreed is never listed as agreed", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", serve(LIKELY_FIELDS));
    await settle();
    expect(kinds("kinds-matched")).not.toContain("ASSET");
    expect(kinds("kinds-not-matched")).not.toContain("BORROWER");
  });

  it("shows none for an empty kinds_not_matched and shows the agreed fields of an EXACT alert", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", serve({ ...BASE, alert_id: ID }));
    await settle();
    expect(screen.getByTestId("match-kind")).toHaveTextContent("EXACT");
    expect(kinds("kinds-matched")).toHaveLength(8);
    expect(listText("kinds-not-matched")).toBe("none");
    expect(kinds("kinds-not-matched")).toEqual([]);
  });

  it("labels the explanation source for TEMPLATE and for MODEL", async () => {
    const template = renderSignedIn(<AlertDetailPage />, "ANALYST", serve(LIKELY_ASSET));
    await settle();
    expect(screen.getByTestId("explanation-source")).toHaveTextContent(
      "Written from a template (TEMPLATE)",
    );
    expect(template.calls()).toHaveLength(1);
  });

  it("labels a MODEL explanation", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", serve({ ...LIKELY_FIELDS, alert_id: ID }));
    await settle();
    expect(screen.getByTestId("explanation-source")).toHaveTextContent(
      "Written by a model (MODEL)",
    );
  });

  it("renders no token value, no unknown field, no bank name and no hash-like string", async () => {
    const leaky = {
      ...LIKELY_ASSET,
      tokens: ["a".repeat(64)],
      asset_token: "b".repeat(64),
      other_bank: "Northgate Bank",
      other_member_id: "b22cfcf4-0e9d-5315-8781-283c4872ae4e",
    };
    renderSignedIn(<AlertDetailPage />, "ANALYST", serve(leaky));
    await settle();
    const text = screen.getByRole("main").textContent!;
    expect(text).not.toMatch(/[0-9a-f]{64}/i);
    expect(text).not.toContain("b22cfcf4");
    for (const bank of BANKS) expect(text.toLowerCase()).not.toContain(bank.label.toLowerCase());
    expect(text).not.toContain(String(LIKELY_ASSET.registry_case_id));
  });
});

describe("alerts list basis column", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    pathname = `/alerts/${ID}`;
  });

  it("shows match kind and match basis for each row so the two likely alerts can be told apart", async () => {
    pathname = "/alerts";
    renderSignedIn(<AlertsPage />, "ANALYST", () =>
      json({ items: [LIKELY_ASSET, LIKELY_FIELDS], total: 2, limit: 50, offset: 0 }),
    );
    await settle();
    expect(screen.getByRole("columnheader", { name: "Match" })).toBeInTheDocument();
    const rows = screen.getAllByTestId("data-table-row");
    expect(rows.map((r) => within(r).getByTestId("alert-match-kind").textContent)).toEqual([
      "LIKELY",
      "LIKELY",
    ]);
    expect(rows.map((r) => within(r).getByTestId("alert-match-basis").textContent)).toEqual([
      "ASSET",
      "FIELDS",
    ]);
  });
});
