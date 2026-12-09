// The row outcomes screen (SPEC 7 scene 2; SPEC_DECISIONS 86, 87; RUBRIC SC-02): rows as the bank
// returned them and paged over any size, and the certificate counts summed over EVERY page of the
// submission's certificates shown beside the tape counts, with no verdict.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import TapeItemsPage from "@/app/(bank)/tapes/[submissionId]/items/page";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const ID = "a998c317-4917-56ec-a147-64f2358618ad";
const params = { submissionId: ID };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => `/tapes/${params.submissionId}/items`,
  useParams: () => params,
}));

type Row = Record<string, unknown>;
const TAPE = example("tape.response.json") as { counts: Record<string, number> } & Row;
const ITEMS = example("tape_items.response.json") as { items: Row[] };
const CERTIFICATE = (example("certificates.response.json") as { items: Row[] }).items[0]!;
const FIELDS = ["checked", "locked", "held", "released", "rejected"] as const;

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

/** A certificate whose summary differs by index, so a missed page or a swapped field shows. */
function certificate(i: number): Row {
  const checked = 1 + (i % 5);
  const locked = i % 3;
  return {
    ...CERTIFICATE,
    certificate_id: `00000000-0000-4000-8000-${String(i).padStart(12, "0")}`,
    summary: { checked, locked, held: i % 2, released: i % 4, rejected: i % 7 },
  };
}

/** Answers `limit` and `offset` the way the bank does, from `all`. */
function pageOf(all: Row[], url: URL, defaultLimit: number) {
  const limit = Number(url.searchParams.get("limit") ?? defaultLimit);
  const offset = Number(url.searchParams.get("offset") ?? 0);
  return json({ items: all.slice(offset, offset + limit), total: all.length, limit, offset });
}

function sums(all: Row[]) {
  const total = Object.fromEntries(FIELDS.map((f) => [f, 0]));
  for (const c of all)
    for (const f of FIELDS) total[f]! += (c.summary as Record<string, number>)[f]!;
  return total as Record<(typeof FIELDS)[number], number>;
}

function bank(certificates: Row[], items: Row[], counts: Record<string, number> = TAPE.counts) {
  const handler: Handler = (_request, url) => {
    if (url.pathname === `/v1/tapes/${ID}`) return json({ ...TAPE, counts });
    if (url.pathname === `/v1/tapes/${ID}/items`) return pageOf(items, url, 50);
    if (url.pathname === "/v1/certificates") return pageOf(certificates, url, 50);
    return notFound();
  };
  return handler;
}

function lockedRow(n: number): Row {
  return {
    row_number: n,
    raw_id: `10000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    disposition: "ACCEPTED_NEW",
    loan_id: `20000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    loan_state: "LOCKED",
    issues: [],
    checks: [{ check_type: "TITLE_EXISTS", result: "PASS", reason_code: "TITLE_FOUND" }],
    registry: {
      request_id: "8ffaf16b-51b7-5fe1-bf03-fca71c3deb07",
      result: "LOCKED",
      match_kind: null,
      match_basis: null,
      kinds_matched: [],
      registry_case_id: null,
      certificate_id: "2426ba86-decd-54ff-a844-9f712adb8354",
    },
  };
}

describe("tape row outcomes", () => {
  beforeEach(() => {
    params.submissionId = ID;
  });
  afterEach(() => vi.unstubAllGlobals());

  it("sums the summaries over every page of certificates, not the first page", async () => {
    const certificates = Array.from({ length: 450 }, (_, i) => certificate(i));
    const expected = sums(certificates);
    expect(expected).not.toEqual(sums(certificates.slice(0, 200)));
    const { calls } = renderSignedIn(
      <TapeItemsPage />,
      "ANALYST",
      bank(certificates, [lockedRow(1)]),
    );
    await settle();

    const certificateReads = calls()
      .map((c) => new URL(c.url))
      .filter((u) => u.pathname === "/v1/certificates");
    expect(certificateReads.map((u) => u.search)).toEqual([
      `?submission_id=${ID}&limit=200&offset=0`,
      `?submission_id=${ID}&limit=200&offset=200`,
      `?submission_id=${ID}&limit=200&offset=400`,
    ]);
    for (const f of FIELDS)
      expect(screen.getByTestId(`sum-${f}`), f).toHaveTextContent(`${expected[f]}`);
    expect(screen.getByTestId("certificates-summed")).toHaveTextContent(
      "Summed over 450 certificates.",
    );
  });

  it("reads each summary field against its mapped tape count", async () => {
    const counts = {
      ...TAPE.counts,
      items_submitted: 11,
      items_locked: 22,
      items_conflict: 33,
      items_released: 44,
      items_rejected: 55,
    };
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], [lockedRow(1)], counts));
    await settle();
    const table = screen.getByRole("table", { name: "Certificate counts against tape counts" });
    const rows = within(table).getAllByTestId("data-table-row");
    const read = rows.map((r) =>
      within(r)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    );
    expect(read).toEqual([
      ["checked", "2", "items_submitted", "11"],
      ["locked", "1", "items_locked", "22"],
      ["held", "1", "items_conflict", "33"],
      ["released", "1", "items_released", "44"],
      ["rejected", "1", "items_rejected", "55"],
    ]);
  });

  it("shows both sets of numbers and no verdict, whether or not they agree", async () => {
    const counts = { ...TAPE.counts, items_submitted: 999 };
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], [lockedRow(1)], counts));
    await settle();
    const section = screen
      .getByRole("heading", { name: "Certificate counts against tape counts", level: 2 })
      .closest("section")!;
    expect(section).toHaveTextContent("999");
    expect(section.textContent).not.toMatch(/match|differ|agree|equal|mismatch|ok\b|error/i);
  });

  it("shows the contract error and no sum when a certificate page fails", async () => {
    const certificates = Array.from({ length: 450 }, (_, i) => certificate(i));
    const handler = bank(certificates, [lockedRow(1)]);
    renderSignedIn(<TapeItemsPage />, "ANALYST", (request, url) =>
      url.pathname === "/v1/certificates" && url.searchParams.get("offset") === "200"
        ? json({ error: { code: "INTERNAL", message: "Try later.", request_id: "r-500" } }, 500)
        : handler(request, url),
    );
    await settle();
    expect(screen.getAllByTestId("error-code")[0]).toHaveTextContent("INTERNAL");
    expect(screen.queryByTestId("sum-checked")).toBeNull();
  });

  it("pages the rows of a tape of 1203 rows and shows the total", async () => {
    const rows = Array.from({ length: 1203 }, (_, i) => lockedRow(i + 1));
    const { calls } = renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], rows));
    await settle();
    expect(screen.getByTestId("pager-range")).toHaveTextContent("Rows 1 to 50 of 1203");
    expect(calls().map((c) => new URL(c.url).search)).toContain("?offset=0");
    // The pager is replaced by a loading view while a page loads, so ask for the button each time.
    for (let page = 1; page <= 24; page++) {
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      await settle(4);
    }
    const reads = calls()
      .map((c) => new URL(c.url))
      .filter((u) => u.pathname === `/v1/tapes/${ID}/items`)
      .map((u) => u.searchParams.get("offset"));
    expect(reads).toContain("500");
    expect(reads[reads.length - 1]).toBe("1200");
    expect(screen.getByTestId("pager-range")).toHaveTextContent("Rows 1201 to 1203 of 1203");
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    const table = screen.getByRole("table", { name: "Row outcomes" });
    expect(within(table).getAllByTestId("data-table-row")).toHaveLength(3);
  });

  it("shows a row cleaning rejected with no loan and its issues", async () => {
    const rejected: Row = {
      row_number: 7,
      raw_id: "30000000-0000-4000-8000-000000000007",
      disposition: "REJECTED",
      loan_id: null,
      loan_state: null,
      issues: [
        {
          issue_id: "40000000-0000-4000-8000-000000000001",
          field: "vin",
          problem: "VIN_BAD_CHECK_DIGIT",
          action: "REJECTED",
        },
        {
          issue_id: "40000000-0000-4000-8000-000000000002",
          field: "row",
          problem: "ROW_TOO_SHORT",
          action: "REJECTED",
        },
      ],
      checks: [],
      registry: null,
    };
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], [rejected]));
    await settle();
    const row = within(screen.getByRole("table", { name: "Row outcomes" })).getByTestId(
      "data-table-row",
    );
    expect(within(row).getByTestId("item-disposition")).toHaveTextContent("REJECTED");
    expect(within(row).getByTestId("item-loan-state")).toHaveTextContent("none");
    expect(within(row).getByTestId("item-issues").textContent).toBe(
      "vin: VIN_BAD_CHECK_DIGIT, REJECTEDrow: ROW_TOO_SHORT, REJECTED",
    );
    expect(within(row).getByTestId("item-registry")).toHaveTextContent("none");
    expect(within(row).queryByTestId("item-certificate")).toBeNull();
  });

  it("shows the registry answer and links the certificate, with no CONFLICT on an honest pledge", async () => {
    const rows = [lockedRow(1), lockedRow(2), lockedRow(3)];
    const counts = { ...TAPE.counts, items_conflict: 0, items_locked: 3 };
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], rows, counts));
    await settle();
    const table = screen.getByRole("table", { name: "Row outcomes" });
    expect(within(table).queryByText(/CONFLICT/)).toBeNull();
    expect(screen.getByTestId("count-items_conflict")).toHaveTextContent("0");
    const registry = within(table).getAllByTestId("item-registry");
    expect(registry.map((r) => r.textContent)).toEqual(["LOCKED", "LOCKED", "LOCKED"]);
    expect(within(table).getAllByTestId("item-certificate")[0]).toHaveAttribute(
      "href",
      "/certificates/2426ba86-decd-54ff-a844-9f712adb8354",
    );
  });

  it("shows a CONFLICT row as the bank returned it", async () => {
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], ITEMS.items));
    await settle();
    expect(screen.getByTestId("item-registry")).toHaveTextContent("CONFLICT, EXACT");
    expect(screen.getByTestId("item-loan-state")).toHaveTextContent("CONFLICT");
  });

  it("shows the contract error and no counts for an unknown tape", async () => {
    renderSignedIn(<TapeItemsPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getAllByTestId("error-code")[0]).toHaveTextContent("NOT_FOUND");
    expect(screen.queryByTestId("count-rows")).toBeNull();
  });

  it("makes no call for an id that is not a UUID", async () => {
    params.submissionId = "1HGCM82633A004352";
    const { calls } = renderSignedIn(<TapeItemsPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("not-found")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("is not available to an auditor and requests nothing", async () => {
    const { calls } = renderSignedIn(<TapeItemsPage />, "ADMIN", () => notFound());
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("reads only its own bank", async () => {
    const { calls } = renderSignedIn(
      <TapeItemsPage />,
      "ANALYST",
      bank([certificate(1)], [lockedRow(1)]),
    );
    await settle();
    for (const call of calls()) expect(call.url.startsWith(HARBOR)).toBe(true);
  });

  it("shows the outcome by loan state as the tape's own counts, each linking its loans", async () => {
    const counts = {
      ...TAPE.counts,
      items_locked: 40,
      items_conflict: 11,
      loans_held_local: 3,
      items_released: 0,
      items_submitted: 51,
    };
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], [lockedRow(1)], counts));
    await settle();
    const expected = { LOCKED: 40, CONFLICT: 11, HELD_LOCAL: 3, RELEASED: 0 };
    for (const [state, count] of Object.entries(expected)) {
      expect(screen.getByTestId(`outcome-${state}`)).toHaveTextContent(String(count));
      expect(screen.getByTestId(`outcome-link-${state}`)).toHaveAttribute(
        "href",
        `/loans?submission=${ID}&state=${state}`,
      );
    }
  });

  it("reads the outcome counts from the bank, not from the rows on screen", async () => {
    // One LOCKED row on screen, but the bank's counts say 7 locked and 2 in conflict.
    const counts = { ...TAPE.counts, items_locked: 7, items_conflict: 2 };
    renderSignedIn(<TapeItemsPage />, "ANALYST", bank([certificate(1)], [lockedRow(1)], counts));
    await settle();
    expect(screen.getByTestId("outcome-LOCKED")).toHaveTextContent("7");
    expect(screen.getByTestId("outcome-CONFLICT")).toHaveTextContent("2");
  });
});
