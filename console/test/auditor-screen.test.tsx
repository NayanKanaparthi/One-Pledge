// The Auditor screen (SPEC 7 scene 9; SPEC_DECISIONS 6, 9, 10, 24, 113): an ADMIN sees the bank's
// stored report, presses Verify to have the bank re-verify from seq 1, and on a broken registry
// chain sees the ledger headers around `first_bad_event_seq` with that row, and only it, marked.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import AuditorPage from "@/app/(bank)/auditor/page";
import { AuditorScreen } from "@/features/integrity/auditor-screen";

import { example, json } from "./fake-bank";
import { HARBOR, renderSignedIn, TOKEN } from "./signed-in";

// One router object: the session provider's effect depends on it, as in the real app.
const router = { push: vi.fn(), replace: vi.fn(), refresh: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/auditor",
  useSearchParams: () => new URLSearchParams(),
}));

const OK = example("integrity.response.json");
const BROKEN = example("integrity.broken.response.json");
const HEADERS_CALL = "/api/registry/headers?seq=7";

function header(seq: number) {
  const hash = (n: number) => n.toString(16).padStart(64, "0");
  return {
    seq,
    event_type: "LOCK_ACQUIRED",
    payload_hash: hash(seq + 1000),
    prev_hash: hash(seq - 1),
    event_hash: hash(seq),
    recorded_at: "2026-11-16T16:19:00Z",
    schema_version: 1,
  };
}
const AROUND_7 = { events: [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map(header), head_seq: 40 };

async function settle() {
  for (let i = 0; i < 10; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

/** Sends this console's own route calls to `route`; every bank call still goes to the fake bank. */
function routeConsoleCalls(route: (path: string) => Response) {
  const consoleCalls: string[] = [];
  const bankFetch = globalThis.fetch;
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input instanceof Request ? input.url : input);
    if (url.startsWith("/api/")) {
      consoleCalls.push(url);
      return route(url);
    }
    return bankFetch(input, init);
  });
  return consoleCalls;
}

const verifyButton = () => screen.getByTestId("verify-integrity");

describe("auditor screen", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows ADMIN the stored report; a clean chain marks no row and asks for no headers", async () => {
    const { calls } = renderSignedIn(<AuditorPage />, "ADMIN", () => json(OK));
    const consoleCalls = routeConsoleCalls(() => json(AROUND_7));
    await settle();
    expect(calls().map((c) => [c.method, c.url])).toEqual([["GET", `${HARBOR}/v1/integrity`]]);
    expect(screen.getByTestId("integrity-status")).toHaveTextContent("OK");
    expect(screen.getByTestId("chain-status")).toHaveTextContent("OK");
    expect(screen.getByTestId("no-break")).toHaveTextContent("No break found.");
    expect(screen.queryByTestId("bad-event-row")).toBeNull();
    expect(screen.queryByTestId("ledger-around")).toBeNull();
    expect(consoleCalls).toEqual([]);
    expect(screen.getByTestId("section-database_controls")).toHaveTextContent("OK");
  });

  it("verifies on the tab's bank and marks the first bad entry the bank named, and only it", async () => {
    const { calls } = renderSignedIn(<AuditorPage />, "ADMIN", (request) =>
      json(request.method === "POST" ? BROKEN : OK),
    );
    const consoleCalls = routeConsoleCalls(() => json(AROUND_7));
    await settle();
    fireEvent.click(verifyButton());
    await settle();
    const verify = calls().find((c) => c.method === "POST");
    expect(verify).toMatchObject({
      url: `${HARBOR}/v1/integrity/verify`,
      authorization: `Bearer ${TOKEN}`,
    });
    expect(screen.getByTestId("integrity-status")).toHaveTextContent("BROKEN");
    expect(screen.getByTestId("failure-reason")).toHaveTextContent("CHAIN_BREAK");
    expect(screen.getByTestId("failure-checkpoint-seq")).toHaveTextContent("2");
    expect(screen.getByTestId("failure-first-bad-seq")).toHaveTextContent("7");
    expect(consoleCalls).toEqual([HEADERS_CALL]);
    expect(screen.getAllByTestId("header-row")).toHaveLength(10);
    const marked = screen.getAllByTestId("bad-event-row");
    expect(marked).toHaveLength(1);
    expect(within(marked[0]!).getByTestId("header-seq")).toHaveTextContent("7");
    expect(marked[0]).toHaveAttribute("aria-current", "true");
    expect(marked[0]).toHaveTextContent("First bad entry");
    expect(marked[0]).toHaveTextContent(header(7).event_hash);
    expect(screen.getByRole("region", { name: "Ledger headers around seq 7" }).tabIndex).toBe(0);
  });

  it("marks the entry when the stored report is already broken", async () => {
    renderSignedIn(<AuditorPage />, "ADMIN", () => json(BROKEN));
    const consoleCalls = routeConsoleCalls(() => json(AROUND_7));
    await settle();
    expect(consoleCalls).toEqual([HEADERS_CALL]);
    expect(within(screen.getByTestId("bad-event-row")).getByTestId("header-seq")).toHaveTextContent(
      "7",
    );
  });

  it.each([
    [502, "REGISTRY_UNAVAILABLE", "The registry did not answer."],
    [503, "SERVICE_UNAVAILABLE", "The bank is not ready."],
  ])("shows verify's %i as an error and keeps the stored report", async (status, code, message) => {
    renderSignedIn(<AuditorPage />, "ADMIN", (request) =>
      request.method === "POST"
        ? json({ error: { code, message, request_id: "r-1" } }, status)
        : json(OK),
    );
    routeConsoleCalls(() => json(AROUND_7));
    await settle();
    fireEvent.click(verifyButton());
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent(code);
    expect(screen.getByTestId("error-message")).toHaveTextContent(message);
    expect(screen.getByTestId("integrity-status")).toHaveTextContent("OK");
    expect(screen.queryByTestId("bad-event-row")).toBeNull();
  });

  it("shows the headers route's error but still the bank's failure", async () => {
    renderSignedIn(<AuditorPage />, "ADMIN", () => json(BROKEN));
    routeConsoleCalls(() =>
      json(
        {
          error: {
            code: "SERVICE_UNAVAILABLE",
            message: "The registry did not answer.",
            request_id: "r-2",
          },
        },
        502,
      ),
    );
    await settle();
    expect(screen.getByTestId("failure-first-bad-seq")).toHaveTextContent("7");
    expect(screen.getByTestId("error-message")).toHaveTextContent("The registry did not answer.");
    expect(screen.queryByTestId("bad-event-row")).toBeNull();
  });

  it("shows an analyst no auditor screen and requests nothing", async () => {
    const { calls } = renderSignedIn(<AuditorPage />, "ANALYST", () => json(OK));
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("offers Verify only to a role roles.ts gives VERIFY_INTEGRITY", async () => {
    renderSignedIn(<AuditorScreen />, "CREDIT_OFFICER", () => json(OK));
    await settle();
    expect(screen.getByTestId("integrity-status")).toHaveTextContent("OK");
    expect(screen.queryByTestId("verify-integrity")).toBeNull();
  });
});
