// One loan's lineage (SPEC 7 scene 5; SPEC_DECISIONS 23, 95): a held loan shows a failed title check
// with its evidence, no registry request and no codes; no code, key or hash is ever rendered.
import { act, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import LoanLineagePage from "@/app/(bank)/loans/[loanId]/page";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const ID = "0e536c29-42d9-5a1a-b251-7e4eb929e6da";
const params = { loanId: ID };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => `/loans/${params.loanId}`,
  useParams: () => params,
}));

type Row = Record<string, unknown>;
const LINEAGE = example("loan_lineage.response.json") as {
  loan: Row;
  steps: Row[];
  tokens: Row[];
  alerts: Row[];
  audit: Row[];
};

/** The example's step with the title check failed, nothing sent to the registry and no codes. */
function held(): typeof LINEAGE {
  const step = LINEAGE.steps[0]!;
  const checks = (step.checks as Row[]).map((c) =>
    c.check_type === "TITLE_EXISTS"
      ? {
          ...c,
          result: "FAIL",
          reason_code: "TITLE_NOT_FOUND",
          evidence: { source: "outside_records.titles", found: false },
        }
      : c,
  );
  return {
    ...LINEAGE,
    loan: { ...LINEAGE.loan, state: "HELD_LOCAL", open_alert_count: 0 },
    steps: [
      {
        ...step,
        disposition: "ACCEPTED_NEW",
        checks,
        registry_request: null,
        certificate: null,
      },
    ],
    tokens: [],
    alerts: [],
  };
}

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

const serve =
  (lineage: unknown): Handler =>
  (_request, url) =>
    url.pathname === `/v1/loans/${ID}/lineage` ? json(lineage) : notFound();

const text = () => screen.getByRole("main").textContent!;

describe("loan lineage", () => {
  beforeEach(() => {
    params.loanId = ID;
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows a held loan: state, a failed title check with evidence, no registry request, no codes", async () => {
    const { calls } = renderSignedIn(<LoanLineagePage />, "ANALYST", serve(held()));
    await settle();
    expect(calls().map((c) => c.url)).toEqual([`${HARBOR}/v1/loans/${ID}/lineage`]);
    expect(screen.getByTestId("loan-state")).toHaveTextContent("HELD_LOCAL");
    const checks = screen.getAllByTestId("lineage-check");
    expect(checks.map((c) => within(c).getByTestId("check-type").textContent)).toEqual([
      "TITLE_EXISTS",
      "LIENHOLDER_MATCH",
      "PAYMENTS_RECEIVED",
      "CONTRACT_PRESENT",
    ]);
    const title = checks[0]!;
    expect(within(title).getByTestId("check-result")).toHaveTextContent("FAIL");
    expect(within(title).getByTestId("check-reason")).toHaveTextContent("TITLE_NOT_FOUND");
    // Flat evidence is shown as key-value pairs, each value as JSON text (SPEC_DECISIONS 140).
    const evidence = within(title).getByTestId("check-evidence");
    const found = within(evidence).getByText("found");
    expect(found.tagName).toBe("DT");
    expect(found.nextElementSibling).toHaveTextContent(/^false$/);
    expect(screen.getByTestId("registry-request-none")).toBeInTheDocument();
    expect(screen.queryByTestId("registry-request")).toBeNull();
    expect(screen.getByTestId("codes-held")).toHaveTextContent(
      "Registry codes held by this bank for this loan: none.",
    );
    expect(screen.getByTestId("step-certificate")).toHaveTextContent("none");
  });

  it("links a step to its tape's row outcomes, where the tape counts are", async () => {
    renderSignedIn(<LoanLineagePage />, "ANALYST", serve(held()));
    await settle();
    const step = LINEAGE.steps[0]!;
    expect(screen.getByRole("link", { name: String(step.file_name) })).toHaveAttribute(
      "href",
      `/tapes/${step.submission_id}/items`,
    );
  });

  it("shows the registry request of a sent loan, and never a code, key or hash", async () => {
    renderSignedIn(<LoanLineagePage />, "ANALYST", serve(LINEAGE));
    await settle();
    expect(screen.getByTestId("request-result")).toHaveTextContent("CONFLICT");
    expect(screen.getByTestId("request-status")).toHaveTextContent("201");
    expect(screen.queryByTestId("registry-request-none")).toBeNull();
    expect(screen.getByTestId("codes-held")).toHaveTextContent(
      `${LINEAGE.tokens.length} (not shown)`,
    );
    for (const token of LINEAGE.tokens) expect(text()).not.toContain(String(token.token));
    const request = LINEAGE.steps[0]!.registry_request as Row;
    expect(text()).not.toContain(String(request.idempotency_key));
    expect(text()).not.toMatch(/[0-9a-f]{64}/i);
  });

  it("lists the loan's alerts as links to their detail", async () => {
    const alert = example("alert.response.json") as Row;
    renderSignedIn(<LoanLineagePage />, "ANALYST", serve({ ...LINEAGE, alerts: [alert] }));
    await settle();
    expect(screen.getByRole("link", { name: String(alert.alert_id) })).toHaveAttribute(
      "href",
      `/alerts/${alert.alert_id}`,
    );
  });

  it("shows the contract error and no loan data for an unknown loan", async () => {
    renderSignedIn(<LoanLineagePage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("NOT_FOUND");
    expect(screen.queryByTestId("loan-state")).toBeNull();
    expect(screen.queryByTestId("codes-held")).toBeNull();
  });

  it("makes no call for an id that is not a UUID", async () => {
    params.loanId = "1HGCM82633A004352";
    const { calls } = renderSignedIn(<LoanLineagePage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("not-found")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("is not available to an auditor and requests nothing", async () => {
    const { calls } = renderSignedIn(<LoanLineagePage />, "ADMIN", serve(held()));
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });
});
