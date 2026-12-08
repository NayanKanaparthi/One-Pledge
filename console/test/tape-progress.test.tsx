// The progress screen (SPEC 7 scene 1; SPEC_DECISIONS 81 to 83): it polls the bank every second,
// marks only the stages the bank's stage_history holds, shows the counts and certificates as
// returned, stops at COMPLETED or FAILED, and offers Retry only to a role roles.ts allows.
import { act, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import TapeProgressPage from "@/app/(bank)/tapes/[submissionId]/page";
import { POLL_MS } from "@/features/tapes/use-tapes";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const ID = "a998c317-4917-56ec-a147-64f2358618ad";
const params = { submissionId: ID };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => `/tapes/${params.submissionId}`,
  useParams: () => params,
}));

type Tape = { status: string; stage_history: { status: string; at: string }[] } & Record<
  string,
  unknown
>;
const DONE = example("tape.response.json") as Tape;
const CERTIFICATES = example("certificates.response.json");
const NO_CERTIFICATES = { items: [], total: 0, limit: 50, offset: 0 };
const ORDER = ["RECEIVED", "CLEANED", "CHECKED", "TOKENIZED", "SUBMITTED", "COMPLETED"];

/** The tape as the bank reports it after `n` stages (1 is RECEIVED only). */
function after(n: number): Tape {
  const history = DONE.stage_history.slice(0, n);
  return { ...DONE, status: history[n - 1]!.status, stage_history: history };
}

/** Lets fetches and React finish; setImmediate is real while setTimeout is faked. */
async function settle() {
  for (let i = 0; i < 15; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

async function nextPoll() {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(POLL_MS);
  });
  await settle();
}

function reached() {
  return ORDER.filter((s) => screen.getByTestId(`stage-${s}`).dataset.reached === "yes");
}

function tapeReads(calls: { url: string }[]) {
  return calls.filter((c) => c.url === `${HARBOR}/v1/tapes/${ID}`).length;
}

describe("tape progress", () => {
  beforeEach(() => {
    params.submissionId = ID;
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("follows the stages as the bank reports them, then the certificate, then stops", async () => {
    let reads = 0;
    const bank: Handler = (_request, url) => {
      if (url.pathname === `/v1/tapes/${ID}`) return json(after(Math.min(++reads, 6)));
      if (url.pathname === "/v1/certificates")
        return json(reads >= 5 ? CERTIFICATES : NO_CERTIFICATES);
      return notFound();
    };
    const { calls } = renderSignedIn(<TapeProgressPage />, "ANALYST", bank);
    await settle();

    expect(reached()).toEqual(["RECEIVED"]);
    expect(screen.getByTestId("tape-status")).toHaveTextContent("RECEIVED");
    expect(screen.getByTestId("empty-state")).toHaveTextContent(
      "No certificate for this tape yet.",
    );
    expect(calls()[1]?.url).toBe(`${HARBOR}/v1/certificates?submission_id=${ID}&offset=0`);

    for (let n = 2; n <= 6; n++) {
      await nextPoll();
      expect(reached()).toEqual(ORDER.slice(0, n));
      expect(screen.getByTestId("tape-status")).toHaveTextContent(ORDER[n - 1]!);
    }
    expect(screen.getByTestId("stage-TOKENIZED")).toHaveTextContent("Scramble");
    expect(screen.getByTestId("stage-TOKENIZED")).toHaveTextContent("2026-10-22T14:03:10Z");
    expect(screen.getByTestId("certificate-id")).toHaveTextContent(
      "2426ba86-decd-54ff-a844-9f712adb8354",
    );
    expect(screen.getByTestId("certificate-verified")).toHaveTextContent("VERIFIED");
    expect(screen.getByTestId("summary-locked")).toHaveTextContent("2");
    expect(screen.getByTestId("poll-state")).toHaveTextContent("Not checking for changes.");

    const readsAtEnd = tapeReads(calls());
    expect(readsAtEnd).toBe(6);
    await nextPoll();
    await nextPoll();
    expect(tapeReads(calls())).toBe(readsAtEnd);
  });

  it("links the progress page to the row outcomes of the same tape", async () => {
    renderSignedIn(<TapeProgressPage />, "ANALYST", (_r, url) =>
      url.pathname === "/v1/certificates" ? json(NO_CERTIFICATES) : json(after(2)),
    );
    await settle();
    expect(screen.getByTestId("items-link")).toHaveAttribute("href", `/tapes/${ID}/items`);
  });

  it("links each lead count to this tape's loans in the state it counts", async () => {
    renderSignedIn(<TapeProgressPage />, "ANALYST", (_r, url) =>
      url.pathname === "/v1/certificates" ? json(NO_CERTIFICATES) : json(DONE),
    );
    await settle();
    const links: [string, string][] = [
      ["rows", ""],
      ["items_locked", "&state=LOCKED"],
      ["items_conflict", "&state=CONFLICT"],
      ["loans_held_local", "&state=HELD_LOCAL"],
    ];
    for (const [field, state] of links)
      expect(screen.getByTestId(`count-link-${field}`)).toHaveAttribute(
        "href",
        `/loans?submission=${ID}${state}`,
      );
  });

  it("shows a skipped stage unmarked and counts that do not add up exactly as returned", async () => {
    const odd = {
      ...DONE,
      status: "CHECKED",
      stage_history: DONE.stage_history.filter((s) => s.status !== "CLEANED").slice(0, 2),
      counts: { ...(DONE.counts as object), rows: 3, loans_accepted: 99, items_locked: 41 },
    };
    renderSignedIn(<TapeProgressPage />, "ANALYST", (_r, url) =>
      url.pathname === "/v1/certificates" ? json(NO_CERTIFICATES) : json(odd),
    );
    await settle();
    expect(reached()).toEqual(["RECEIVED", "CHECKED"]);
    expect(screen.getByTestId("stage-CLEANED")).toHaveTextContent("Not yet");
    expect(screen.getByTestId("count-rows")).toHaveTextContent("3");
    expect(screen.getByTestId("count-loans_accepted")).toHaveTextContent("99");
    expect(screen.getByTestId("count-items_locked")).toHaveTextContent("41");
  });

  const failed = {
    ...after(4),
    status: "FAILED",
    failed_stage: "SUBMITTED",
    failure_code: "REGISTRY_UNAVAILABLE",
    attempts: 5,
  };

  it("shows a FAILED tape's stage and code, stops, and gives an analyst no Retry", async () => {
    const { calls } = renderSignedIn(<TapeProgressPage />, "ANALYST", (_r, url) =>
      url.pathname === "/v1/certificates" ? json(NO_CERTIFICATES) : json(failed),
    );
    await settle();
    expect(screen.getByTestId("tape-failure")).toHaveTextContent(
      "Failed at SUBMITTED with REGISTRY_UNAVAILABLE after 5 attempts.",
    );
    expect(screen.queryByTestId("retry-tape")).toBeNull();
    await nextPoll();
    expect(tapeReads(calls())).toBe(1);
  });

  it("lets a credit officer retry a FAILED tape, then polls again", async () => {
    let retried = false;
    const { calls } = renderSignedIn(<TapeProgressPage />, "CREDIT_OFFICER", (request, url) => {
      if (url.pathname === "/v1/certificates") return json(NO_CERTIFICATES);
      if (url.pathname.endsWith("/retry")) {
        retried = true;
        return json(after(4), 202);
      }
      return json(retried ? after(5) : failed);
    });
    await settle();
    fireEvent.click(screen.getByTestId("retry-tape"));
    await settle();
    expect(calls().filter((c) => c.method === "POST")).toEqual([
      expect.objectContaining({ url: `${HARBOR}/v1/tapes/${ID}/retry` }),
    ]);
    expect(screen.getByTestId("tape-status")).toHaveTextContent("SUBMITTED");
    expect(screen.queryByTestId("tape-failure")).toBeNull();
    await nextPoll();
    expect(tapeReads(calls())).toBe(3);
  });

  it("shows TAPE_NOT_RETRYABLE when the bank refuses the retry", async () => {
    const body = {
      error: { code: "TAPE_NOT_RETRYABLE", message: "Cannot retry.", request_id: "r-409" },
    };
    renderSignedIn(<TapeProgressPage />, "CREDIT_OFFICER", (_r, url) => {
      if (url.pathname === "/v1/certificates") return json(NO_CERTIFICATES);
      return url.pathname.endsWith("/retry") ? json(body, 409) : json(failed);
    });
    await settle();
    fireEvent.click(screen.getByTestId("retry-tape"));
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("TAPE_NOT_RETRYABLE");
  });

  it("stops on an error and resumes with Check again", async () => {
    let down = true;
    const { calls } = renderSignedIn(<TapeProgressPage />, "ANALYST", (_r, url) => {
      if (down) throw new TypeError("Failed to fetch");
      return url.pathname === "/v1/certificates" ? json(NO_CERTIFICATES) : json(after(2));
    });
    await settle();
    expect(screen.getByTestId("error-message")).toHaveTextContent("The service did not answer.");
    await nextPoll();
    expect(tapeReads(calls())).toBe(1);
    down = false;
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    await settle();
    expect(reached()).toEqual(["RECEIVED", "CLEANED"]);
    expect(screen.queryByTestId("error-message")).toBeNull();
  });

  it("refuses an id that is not a UUID without calling the bank", async () => {
    params.submissionId = "1HGCM82633A004352";
    const { calls } = renderSignedIn(<TapeProgressPage />, "ANALYST", () => json(DONE));
    await settle();
    expect(screen.getByTestId("not-found")).toHaveTextContent("No tape submission has this id.");
    expect(calls()).toEqual([]);
  });

  it("shows the bank's NOT_FOUND for an unknown submission", async () => {
    renderSignedIn(<TapeProgressPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("NOT_FOUND");
    expect(screen.queryByTestId("stage-RECEIVED")).toBeNull();
  });

  it("is not available to ADMIN, which makes no tape call", async () => {
    const { calls } = renderSignedIn(<TapeProgressPage />, "ADMIN", () => json(DONE));
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });
});
