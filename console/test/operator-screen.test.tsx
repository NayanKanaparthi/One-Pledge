// The operator page (SPEC 7 scene 6, 8.1; SPEC_DECISIONS 3, 15, 105, 107): the recorded view=full
// ledger and the latest checkpoint as returned, a search that finds no car ID and finds a seq, the
// sign-in form for a page without a session, and errors shown as the contract code.
import { readFileSync } from "node:fs";
import path from "node:path";

import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import OperatorPage from "@/app/operator/page";
import { OperatorScreen } from "@/features/ledger/operator-screen";
import { SESSION_COOKIE, createSession } from "@/lib/operator/session";

import { example, json } from "./fake-bank";

const router = { refresh: vi.fn(), push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router }));
const jar = { value: undefined as string | undefined };
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) =>
      name === SESSION_COOKIE && jar.value ? { name, value: jar.value } : undefined,
  }),
}));

type Event = { seq: number; event_type: string; [key: string]: unknown };
const FIXTURE = JSON.parse(
  readFileSync(path.join(__dirname, "fixtures", "ledger_events.full.json"), "utf8"),
) as { events: Event[]; head_seq: number };
const CHECKPOINT = JSON.parse(
  readFileSync(
    path.resolve(
      __dirname,
      "..",
      "..",
      "contracts",
      "examples",
      "registry",
      "checkpoint_latest.response.json",
    ),
    "utf8",
  ),
);
const VIN = String((example("loans.response.json") as { items: { vin: string }[] }).items[0]!.vin);
const VIN_PATTERN = /\b[A-HJ-NPR-Z0-9]{17}\b/;
const SECRET = "test-session-secret-0123456789";

async function settle(rounds = 10) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

function stubConsole(ledger: () => Response = () => json(FIXTURE)) {
  const urls: string[] = [];
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const url = String(input instanceof Request ? input.url : input);
    urls.push(url);
    if (url === "/api/registry/ledger") return ledger();
    if (url === "/api/registry/checkpoint") return json(CHECKPOINT);
    return json({ error: { code: "NOT_FOUND", message: "No.", request_id: "x" } }, 404);
  });
  return urls;
}

describe("the recorded view=full fixture", () => {
  it("has the LedgerEvent shape, ascending seqs and payloads of codes and ids only", () => {
    const keys = [
      "event_hash",
      "event_type",
      "payload",
      "payload_hash",
      "prev_hash",
      "recorded_at",
      "schema_version",
      "seq",
    ];
    for (const e of FIXTURE.events) {
      expect(Object.keys(e).sort()).toEqual(keys);
      for (const hash of ["event_hash", "payload_hash", "prev_hash"]) {
        expect(e[hash]).toMatch(/^[0-9a-f]{64}$/);
      }
    }
    const seqs = FIXTURE.events.map((e) => e.seq);
    expect(seqs).toEqual([...seqs].sort((a, b) => a - b));
    expect(new Set(FIXTURE.events.map((e) => e.event_type)).size).toBe(6);
    expect(JSON.stringify(FIXTURE)).not.toMatch(VIN_PATTERN);
  });
});

describe("operator screen", () => {
  beforeEach(() => router.refresh.mockClear());
  afterEach(() => vi.unstubAllGlobals());

  it("shows the checkpoint and every fetched event as returned, calling only its own routes", async () => {
    const urls = stubConsole();
    render(<OperatorScreen />);
    await settle();
    expect(screen.getByTestId("checkpoint-seq")).toHaveTextContent(
      String(CHECKPOINT.body.checkpoint_seq),
    );
    expect(screen.getByTestId("checkpoint-head-hash")).toHaveTextContent(CHECKPOINT.body.head_hash);
    expect(screen.getByTestId("checkpoint-key")).toHaveTextContent(CHECKPOINT.signing_key_id);
    expect(screen.getByTestId("ledger-count")).toHaveTextContent(
      `${FIXTURE.events.length} events fetched, up to head seq ${FIXTURE.head_seq}.`,
    );
    const seqs = screen.getAllByTestId("event-seq").map((n) => Number(n.textContent));
    expect(seqs).toEqual(FIXTURE.events.map((e) => e.seq));
    const lock = FIXTURE.events.find((e) => e.event_type === "LOCK_ACQUIRED")!;
    expect(document.body.textContent).toContain(
      (lock.payload as { asset_token: string }).asset_token,
    );
    expect(document.body.textContent).not.toMatch(VIN_PATTERN);
    expect(new Set(urls)).toEqual(new Set(["/api/registry/ledger", "/api/registry/checkpoint"]));
  });

  it("finds nothing for a car ID and sends the typed text nowhere", async () => {
    const urls = stubConsole();
    render(<OperatorScreen />);
    await settle();
    const before = urls.length;
    fireEvent.change(screen.getByTestId("ledger-search"), { target: { value: VIN } });
    expect(screen.getByTestId("ledger-hits")).toHaveTextContent(
      `0 of ${FIXTURE.events.length} events contain the typed text.`,
    );
    expect(screen.queryAllByTestId("event-seq")).toEqual([]);
    expect(screen.getByText("No event contains the typed text.")).toBeInTheDocument();
    expect(urls.length).toBe(before);
  });

  it("finds a seq, and a code typed in upper case", async () => {
    stubConsole();
    render(<OperatorScreen />);
    await settle();
    const conflict = FIXTURE.events.find((e) => e.event_type === "CONFLICT_DETECTED")!;
    fireEvent.change(screen.getByTestId("ledger-search"), {
      target: { value: ` ${conflict.seq} ` },
    });
    expect(screen.getAllByTestId("event-seq").map((n) => n.textContent)).toContain(
      String(conflict.seq),
    );
    const code = (conflict.payload as { claimant_asset_token: string }).claimant_asset_token;
    fireEvent.change(screen.getByTestId("ledger-search"), {
      target: { value: code.toUpperCase() },
    });
    const hits = screen.getAllByTestId("event-type").map((n) => n.textContent);
    expect(hits).toContain("CONFLICT_DETECTED");
    expect(screen.getByTestId("ledger-hits")).toHaveTextContent(`${hits.length} of `);
  });

  it("shows a route error as its contract code, with no data", async () => {
    const down = {
      error: {
        code: "SERVICE_UNAVAILABLE",
        message: "The registry did not answer.",
        request_id: "c-1",
      },
    };
    stubConsole(() => json(down, 502));
    render(<OperatorScreen />);
    await settle();
    const errors = screen.getAllByTestId("error-state");
    expect(within(errors[0]!).getByTestId("error-code")).toHaveTextContent("SERVICE_UNAVAILABLE");
    expect(screen.queryAllByTestId("event-seq")).toEqual([]);
  });

  it("renders the page again for sign-in when a route answers 401", async () => {
    stubConsole(() =>
      json({ error: { code: "UNAUTHENTICATED", message: "Sign in.", request_id: "c" } }, 401),
    );
    render(<OperatorScreen />);
    await settle();
    expect(router.refresh).toHaveBeenCalled();
  });
});

describe("operator page", () => {
  beforeEach(() => {
    vi.stubEnv("OPERATOR_PASSWORD_HASH", "scrypt:N=1024,r=8,p=1:AAAA:AAAA");
    vi.stubEnv("CONSOLE_SESSION_SECRET", SECRET);
  });
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    jar.value = undefined;
  });

  it("shows the sign-in form without a session, or with a forged one, and reads no ledger", async () => {
    const urls = stubConsole();
    for (const cookie of [undefined, createSession("another-secret")]) {
      jar.value = cookie;
      const view = render(await OperatorPage());
      await settle();
      expect(screen.getByTestId("operator-login")).toBeInTheDocument();
      expect(screen.queryByTestId("ledger-search")).toBeNull();
      view.unmount();
    }
    expect(urls).toEqual([]);
  });

  it("shows the operator screen and Sign out with a valid session", async () => {
    stubConsole();
    jar.value = createSession(SECRET);
    render(await OperatorPage());
    await settle();
    expect(screen.getByTestId("ledger-search")).toBeInTheDocument();
    expect(screen.getByTestId("operator-sign-out")).toBeInTheDocument();
    expect(screen.queryByTestId("operator-login")).toBeNull();
  });
});
