// The Loans screen (SPEC 7 scene 5; SPEC_DECISIONS 93, 94): the bank's loans as returned, filters
// kept in the URL as a contract state and a UUID, and a search whose values stay out of every URL.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import LoansPage from "@/app/(bank)/loans/page";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const query = { value: "" };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/loans",
  useSearchParams: () => new URLSearchParams(query.value),
}));

type Row = Record<string, unknown>;
const LOANS = example("loans.response.json") as { items: Row[] };
const LOAN = LOANS.items[0]!;
const VIN = String(LOAN.vin);
const FACILITY = String(LOAN.facility_id);
const FACILITIES = example("facilities.response.json");

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

const bank =
  (loans: unknown = LOANS, search?: () => Response): Handler =>
  (request, url) => {
    if (url.pathname === "/v1/facilities") return json(FACILITIES);
    if (url.pathname === "/v1/loans/search") return search ? search() : json(loans);
    if (url.pathname === "/v1/loans") return json(loans);
    return notFound();
  };

const loanCalls = (calls: { url: string }[]) =>
  calls.filter((c) => c.url.startsWith(`${HARBOR}/v1/loans`) && !c.url.includes("/search"));

describe("loans screen", () => {
  beforeEach(() => {
    query.value = "";
    router.replace.mockClear();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("lists the bank's loans as returned", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    expect(loanCalls(calls()).map((c) => c.url)).toEqual([`${HARBOR}/v1/loans?offset=0`]);
    const row = screen.getByTestId("data-table-row");
    expect(within(row).getByTestId("loan-state")).toHaveTextContent("CONFLICT");
    expect(row).toHaveTextContent("SAF-0048213-01");
    expect(row).toHaveTextContent("$23,450.00");
    expect(within(row).getByTestId("loan-link")).toHaveAttribute("href", `/loans/${LOAN.loan_id}`);
  });

  it("is not available to an auditor and requests nothing", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "ADMIN", bank());
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("sends a contract state and a facility UUID from the URL and nothing else", async () => {
    query.value = `state=HELD_LOCAL&facility=${FACILITY}`;
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    const urls = loanCalls(calls()).map((c) => new URL(c.url));
    expect(urls).toHaveLength(1);
    expect(urls[0]!.searchParams.get("state")).toBe("HELD_LOCAL");
    expect(urls[0]!.searchParams.get("facility_id")).toBe(FACILITY);
    expect((screen.getByTestId("filter-state") as HTMLSelectElement).value).toBe("HELD_LOCAL");
  });

  it.each([
    ["state=held_local", "an unknown state"],
    [`state=${VIN}`, "a VIN as the state"],
    ["facility=not-a-uuid", "a facility that is not a UUID"],
    [`facility=${VIN}`, "a VIN as the facility"],
  ])("ignores %s (%s) and sends no filter", async (value) => {
    query.value = value;
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    expect(loanCalls(calls()).map((c) => c.url)).toEqual([`${HARBOR}/v1/loans?offset=0`]);
  });

  it("writes a chosen filter to the URL as an enum value and a UUID only", async () => {
    renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    fireEvent.change(screen.getByTestId("filter-state"), { target: { value: "HELD_LOCAL" } });
    expect(router.replace).toHaveBeenLastCalledWith("/loans?state=HELD_LOCAL");
    fireEvent.change(screen.getByTestId("filter-facility"), { target: { value: FACILITY } });
    expect(router.replace).toHaveBeenLastCalledWith(`/loans?facility=${FACILITY}`);
  });

  it("offers exactly the contract's five states", async () => {
    renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    const options = within(screen.getByTestId("filter-state")).getAllByRole("option");
    expect(options.map((o) => o.getAttribute("value"))).toEqual([
      "",
      "PENDING",
      "HELD_LOCAL",
      "LOCKED",
      "CONFLICT",
      "RELEASED",
    ]);
  });

  it("keeps the state filter when the facility list fails, with the error at the facility filter", async () => {
    const down = {
      error: { code: "SERVICE_UNAVAILABLE", message: "Try later.", request_id: "r-503" },
    };
    renderSignedIn(<LoansPage />, "ANALYST", (request, url) =>
      url.pathname === "/v1/facilities" ? json(down, 503) : bank()(request, url),
    );
    await settle();
    const facilityError = screen.getByTestId("facility-filter-error");
    expect(within(facilityError).getByTestId("error-code")).toHaveTextContent(
      "SERVICE_UNAVAILABLE",
    );
    expect(screen.queryByTestId("filter-facility")).toBeNull();
    expect(screen.getAllByTestId("error-state")).toHaveLength(1);
    expect(within(screen.getByTestId("filter-state")).getAllByRole("option")).toHaveLength(6);
    fireEvent.change(screen.getByTestId("filter-state"), { target: { value: "HELD_LOCAL" } });
    expect(router.replace).toHaveBeenLastCalledWith("/loans?state=HELD_LOCAL");
    expect(screen.getByTestId("data-table-row")).toBeInTheDocument();
  });

  it("shows the empty sentence when no loan is in the chosen state", async () => {
    query.value = "state=HELD_LOCAL";
    renderSignedIn(<LoansPage />, "ANALYST", bank({ items: [], total: 0, limit: 50, offset: 0 }));
    await settle();
    expect(screen.getByText("This bank has no loan in this state.")).toBeInTheDocument();
  });
});

describe("loans of one tape", () => {
  const SUBMISSION = "a998c317-4917-56ec-a147-64f2358618ad";
  beforeEach(() => {
    query.value = "";
    router.replace.mockClear();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("sends a tape's UUID from the URL as submission_id and names the tape", async () => {
    query.value = `submission=${SUBMISSION}&state=CONFLICT`;
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    const urls = loanCalls(calls()).map((c) => new URL(c.url));
    expect(urls).toHaveLength(1);
    expect(urls[0]!.searchParams.get("submission_id")).toBe(SUBMISSION);
    expect(urls[0]!.searchParams.get("state")).toBe("CONFLICT");
    expect(screen.getByTestId("filter-submission")).toHaveTextContent(SUBMISSION);
  });

  it.each([["submission=not-a-uuid"], [`submission=${VIN}`]])(
    "ignores %s and sends no submission_id",
    async (value) => {
      query.value = value;
      const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
      await settle();
      expect(loanCalls(calls()).map((c) => c.url)).toEqual([`${HARBOR}/v1/loans?offset=0`]);
      expect(screen.queryByTestId("filter-submission")).toBeNull();
    },
  );

  it("keeps the tape when another filter changes, and drops it on request", async () => {
    query.value = `submission=${SUBMISSION}`;
    renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    fireEvent.change(screen.getByTestId("filter-state"), { target: { value: "LOCKED" } });
    expect(router.replace).toHaveBeenLastCalledWith(`/loans?state=LOCKED&submission=${SUBMISSION}`);
    fireEvent.click(screen.getByRole("button", { name: "Show loans of every tape" }));
    expect(router.replace).toHaveBeenLastCalledWith("/loans");
  });
});

describe("loan search", () => {
  beforeEach(() => {
    query.value = "";
    router.replace.mockClear();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("sends the VIN in the POST body and never in a URL", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    fireEvent.change(screen.getByTestId("search-vin"), { target: { value: VIN } });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    const posts = calls().filter((c) => c.method === "POST");
    expect(posts).toHaveLength(1);
    expect(posts[0]!.url).toBe(`${HARBOR}/v1/loans/search`);
    expect(JSON.parse(posts[0]!.body)).toEqual({ vin: VIN });
    for (const call of calls()) expect(call.url).not.toContain(VIN);
    expect(router.replace).not.toHaveBeenCalled();
    expect(
      within(screen.getByTestId("search-results")).getByTestId("loan-state"),
    ).toHaveTextContent("CONFLICT");
  });

  it("sends the lender loan number alone, or both when both are typed, and nothing when empty", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    expect(calls().filter((c) => c.method === "POST")).toHaveLength(0);
    fireEvent.change(screen.getByTestId("search-number"), { target: { value: "SAF-0048213-01" } });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    fireEvent.change(screen.getByTestId("search-vin"), { target: { value: VIN } });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    const bodies = calls()
      .filter((c) => c.method === "POST")
      .map((c) => JSON.parse(c.body));
    expect(bodies).toEqual([
      { lender_loan_number: "SAF-0048213-01" },
      { vin: VIN, lender_loan_number: "SAF-0048213-01" },
    ]);
  });

  it("shows a 422 with the bank's code and message, and its own text never repeats the typed value", async () => {
    const typed = "BADVIN7QX";
    const message = `vin ${typed} is not a valid VIN.`;
    const refused = { error: { code: "VALIDATION_FAILED", message, request_id: "r-422" } };
    renderSignedIn(
      <LoansPage />,
      "ANALYST",
      bank(LOANS, () => json(refused, 422)),
    );
    await settle();
    fireEvent.change(screen.getByTestId("search-vin"), { target: { value: typed } });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    const results = screen.getByTestId("search-results");
    expect(within(results).getByTestId("error-code")).toHaveTextContent("VALIDATION_FAILED");
    // The bank's own message is shown as returned, and it holds the value.
    expect(within(results).getByTestId("error-message")).toHaveTextContent(message);
    // Everything else on the page is the console's: without the bank's message and the field the
    // value was typed into, no text may hold the value.
    const own = document.body.cloneNode(true) as HTMLElement;
    own.querySelectorAll('[data-testid="error-message"], textarea').forEach((n) => n.remove());
    expect(own.textContent).not.toContain(typed);
    expect(own.textContent).toContain("VALIDATION_FAILED");
  });

  it("says when the bank returned its first 50 of more matches, with no pager", async () => {
    const fifty = Array.from({ length: 50 }, (_, i) => ({
      ...LOAN,
      loan_id: `00000000-0000-4000-8000-${String(i).padStart(12, "0")}`,
    }));
    renderSignedIn(
      <LoansPage />,
      "ANALYST",
      bank(LOANS, () => json({ items: fifty, total: 120, limit: 50, offset: 0 })),
    );
    await settle();
    fireEvent.change(screen.getByTestId("search-number"), { target: { value: "SAF" } });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    const results = screen.getByTestId("search-results");
    expect(within(results).getByTestId("search-capped")).toHaveTextContent(
      "First 50 of 120 matches.",
    );
    expect(within(results).getAllByTestId("data-table-row")).toHaveLength(50);
    expect(within(results).queryByTestId("pager-range")).toBeNull();
    expect(within(results).queryByRole("button", { name: "Next" })).toBeNull();
    expect(within(results).queryByRole("button", { name: "Previous" })).toBeNull();
  });

  it("shows a sentence when the search finds no loan of this bank", async () => {
    renderSignedIn(
      <LoansPage />,
      "ANALYST",
      bank(LOANS, () => json({ items: [], total: 0, limit: 50, offset: 0 })),
    );
    await settle();
    fireEvent.change(screen.getByTestId("search-vin"), { target: { value: VIN } });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle();
    expect(screen.getByText("No loan of this bank matches.")).toBeInTheDocument();
  });

  it("sends one POST per VIN line, merges what was found and repeats no VIN", async () => {
    const vins = ["1HGCM82633A004352", "2HGCM82633A004353", "3HGCM82633A004354"];
    const found = (vin: string, id: string) => ({ ...LOAN, loan_id: id, vin });
    const answers: Record<string, unknown[]> = {
      [vins[0]!]: [found(vins[0]!, "11111111-1111-4111-8111-111111111111")],
      [vins[1]!]: [],
      [vins[2]!]: [found(vins[2]!, "33333333-3333-4333-8333-333333333333")],
    };
    const { calls } = renderSignedIn(<LoansPage />, "ANALYST", (request, url) => {
      if (url.pathname !== "/v1/loans/search") return bank()(request, url);
      return request.json().then((body: { vin: string }) => {
        const items = answers[body.vin] ?? [];
        return json({ items, total: items.length, limit: 50, offset: 0 });
      });
    });
    await settle();
    fireEvent.change(screen.getByTestId("search-vin"), {
      target: { value: ` ${vins[0]}\r\n${vins[1]}\n\n${vins[2]} \n` },
    });
    fireEvent.click(screen.getByTestId("search-submit"));
    await settle(20);
    const posts = calls().filter((c) => c.method === "POST");
    expect(posts.map((c) => c.url)).toEqual(Array(3).fill(`${HARBOR}/v1/loans/search`));
    expect(posts.map((c) => JSON.parse(c.body))).toEqual(vins.map((vin) => ({ vin })));
    for (const call of calls()) for (const vin of vins) expect(call.url).not.toContain(vin);
    expect(router.replace).not.toHaveBeenCalled();
    const summary = screen.getByTestId("search-summary");
    expect(summary).toHaveTextContent("2 loans found, 1 searches found no loan.");
    for (const vin of vins) expect(summary.textContent).not.toContain(vin);
    expect(screen.queryAllByTestId("search-capped")).toEqual([]);
    const rows = within(screen.getByTestId("search-results")).getAllByTestId("data-table-row");
    expect(rows.map((r) => within(r).getByTestId("loan-link").getAttribute("href"))).toEqual([
      "/loans/11111111-1111-4111-8111-111111111111",
      "/loans/33333333-3333-4333-8333-333333333333",
    ]);
  });
});
