// One alert and its review actions (SPEC 7 scene 3; SPEC_DECISIONS 89, 90): START_REVIEW for an
// analyst, SUBMIT_POSITION for a credit officer only, the bank's answer shown as it is.
import { act, fireEvent, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AlertDetailPage from "@/app/(bank)/alerts/[alertId]/page";
import { BANKS } from "@/config/banks";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, type Handler } from "./signed-in";

const ID = "0853df78-eeff-5f11-b3be-342bd7849015";
const params = { alertId: ID };
const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => `/alerts/${params.alertId}`,
  useParams: () => params,
}));

type Row = Record<string, unknown>;
const NEW_ALERT = example("alert.response.json") as Row;
const REVIEWING: Row = {
  ...NEW_ALERT,
  status: "REVIEWING",
  reviewed_by: "bffd8d7a-0a79-5119-9605-02ba245c0a17",
  reviewed_at: "2026-10-23T09:00:00Z",
};
const POSITIONED = example("alert_review.response.json") as Row;

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

const reviewPosts = (calls: { method: string; url: string; body: string }[]) =>
  calls.filter((c) => c.method === "POST" && c.url === `${HARBOR}/v1/alerts/${ID}/review`);

/** An alert of `current` that moves to `next` when a review is posted. */
function bank(current: Row, next?: Row, reviewStatus = 200, reviewBody?: unknown): Handler {
  return (request, url) => {
    if (url.pathname === `/v1/alerts/${ID}/review`) return json(reviewBody ?? next, reviewStatus);
    if (url.pathname === `/v1/alerts/${ID}`) return json(current);
    return notFound();
  };
}

describe("alert detail", () => {
  beforeEach(() => {
    params.alertId = ID;
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows the alert's own fields and explanation and no bank name, member id or unknown field", async () => {
    const leaky = {
      ...NEW_ALERT,
      other_bank: "Northgate Bank",
      other_member_id: "b22cfcf4-0e9d-5315-8781-283c4872ae4e",
      role: "HOLDER",
    };
    const { calls } = renderSignedIn(<AlertDetailPage />, "ANALYST", bank(leaky));
    await settle();
    expect(calls().map((c) => c.url)).toEqual([`${HARBOR}/v1/alerts/${ID}`]);
    expect(screen.getByTestId("alert-loan")).toHaveTextContent(String(NEW_ALERT.loan_id));
    expect(screen.getByTestId("alert-role")).toHaveTextContent("HOLDER");
    expect(screen.getByTestId("alert-status")).toHaveTextContent("NEW");
    expect(screen.getByTestId("alert-case-status")).toHaveTextContent("OPEN");
    expect(screen.getByTestId("alert-explanation")).toHaveTextContent(
      String(NEW_ALERT.explanation_text),
    );
    const text = screen.getByRole("main").textContent!.toLowerCase();
    for (const bank of BANKS) expect(text).not.toContain(bank.label.toLowerCase());
    expect(text).not.toContain("b22cfcf4");
    expect(text).not.toContain(String(NEW_ALERT.registry_case_id));
  });

  it("shows the new alert, not the reviewed state of the old one, when the alert id changes", async () => {
    const OTHER_ID = "6b1c8f0e-2f9a-5d57-9a53-0d2d9c1b7a11";
    const other: Row = {
      ...NEW_ALERT,
      alert_id: OTHER_ID,
      loan_id: "9d3f1c52-7a40-5b6e-8c21-4e0f6a7b8c93",
      role: "CLAIMANT",
    };
    const handler: Handler = (request, url) => {
      if (url.pathname === `/v1/alerts/${ID}/review`) return json(REVIEWING);
      if (url.pathname === `/v1/alerts/${ID}`) return json(NEW_ALERT);
      if (url.pathname === `/v1/alerts/${OTHER_ID}`) return json(other);
      return notFound();
    };
    const { rerender } = renderSignedIn(<AlertDetailPage />, "ANALYST", handler);
    await settle();
    fireEvent.click(screen.getByTestId("start-review"));
    await settle();
    expect(screen.getByTestId("alert-status")).toHaveTextContent("REVIEWING");
    expect(screen.getByTestId("alert-loan")).toHaveTextContent(String(NEW_ALERT.loan_id));

    params.alertId = OTHER_ID;
    rerender();
    await settle();
    expect(screen.getByTestId("alert-loan")).toHaveTextContent(String(other.loan_id));
    expect(screen.getByTestId("alert-loan")).not.toHaveTextContent(String(NEW_ALERT.loan_id));
    expect(screen.getByTestId("alert-status")).toHaveTextContent("NEW");
    expect(screen.getByTestId("alert-reviewed-by")).toHaveTextContent("none");
    expect(screen.getByTestId("start-review")).toBeInTheDocument();
  });

  it("shows the contract error and no alert data for an alert that is not this bank's", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("NOT_FOUND");
    expect(screen.queryByTestId("alert-loan")).toBeNull();
    expect(screen.queryByTestId("alert-explanation")).toBeNull();
  });

  it("makes no call for an id that is not a UUID", async () => {
    params.alertId = "1HGCM82633A004352";
    const { calls } = renderSignedIn(<AlertDetailPage />, "ANALYST", () => notFound());
    await settle();
    expect(screen.getByTestId("not-found")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("is not available to an auditor and requests nothing", async () => {
    const { calls } = renderSignedIn(<AlertDetailPage />, "ADMIN", bank(NEW_ALERT));
    await settle();
    expect(screen.getByTestId("screen-not-available")).toBeInTheDocument();
    expect(calls()).toEqual([]);
  });

  it("lets an analyst start a review with START_REVIEW only, and shows the returned alert", async () => {
    const { calls } = renderSignedIn(<AlertDetailPage />, "ANALYST", bank(NEW_ALERT, REVIEWING));
    await settle();
    expect(screen.queryByTestId("position-form")).toBeNull();
    fireEvent.click(screen.getByTestId("start-review"));
    await settle();
    const posts = reviewPosts(calls());
    expect(posts).toHaveLength(1);
    expect(JSON.parse(posts[0]!.body)).toEqual({ action: "START_REVIEW" });
    expect(screen.getByTestId("alert-status")).toHaveTextContent("REVIEWING");
    expect(screen.queryByTestId("start-review")).toBeNull();
  });

  it("gives an analyst no position form even on a REVIEWING alert", async () => {
    renderSignedIn(<AlertDetailPage />, "ANALYST", bank(REVIEWING));
    await settle();
    expect(screen.queryByTestId("position-form")).toBeNull();
    expect(screen.queryByTestId("start-review")).toBeNull();
    expect(screen.queryByTestId("review-heading")).toBeNull();
  });

  it("offers an officer START_REVIEW on a NEW alert and the position form only once REVIEWING", async () => {
    renderSignedIn(<AlertDetailPage />, "CREDIT_OFFICER", bank(NEW_ALERT, REVIEWING));
    await settle();
    expect(screen.getByTestId("start-review")).toBeInTheDocument();
    expect(screen.queryByTestId("position-form")).toBeNull();
    fireEvent.click(screen.getByTestId("start-review"));
    await settle();
    expect(screen.getByTestId("position-form")).toBeInTheDocument();
    expect(screen.queryByTestId("start-review")).toBeNull();
  });

  it("sends SUBMIT_POSITION with the position and note, and shows the returned alert", async () => {
    const { calls } = renderSignedIn(
      <AlertDetailPage />,
      "CREDIT_OFFICER",
      bank(REVIEWING, POSITIONED),
    );
    await settle();
    fireEvent.change(screen.getByTestId("position-select"), {
      target: { value: "CONFIRMED_DOUBLE_PLEDGE" },
    });
    fireEvent.change(screen.getByTestId("position-note"), {
      target: { value: "Lender could not explain the second pledge." },
    });
    fireEvent.click(screen.getByTestId("submit-position"));
    await settle();
    const posts = reviewPosts(calls());
    expect(JSON.parse(posts[0]!.body)).toEqual({
      action: "SUBMIT_POSITION",
      position: "CONFIRMED_DOUBLE_PLEDGE",
      note: "Lender could not explain the second pledge.",
    });
    expect(screen.getByTestId("alert-position")).toHaveTextContent("CONFIRMED_DOUBLE_PLEDGE");
    expect(screen.getByTestId("alert-note")).toHaveTextContent("Lender could not explain");
    expect(screen.queryByTestId("position-form")).toBeNull();
  });

  it("omits an empty note, caps the note at 500 and sends nothing without a position", async () => {
    const { calls } = renderSignedIn(
      <AlertDetailPage />,
      "CREDIT_OFFICER",
      bank(REVIEWING, POSITIONED),
    );
    await settle();
    expect(screen.getByTestId("position-note")).toHaveAttribute("maxlength", "500");
    fireEvent.click(screen.getByTestId("submit-position"));
    await settle();
    expect(reviewPosts(calls())).toHaveLength(0);
    fireEvent.change(screen.getByTestId("position-select"), { target: { value: "DATA_ERROR" } });
    fireEvent.click(screen.getByTestId("submit-position"));
    await settle();
    expect(JSON.parse(reviewPosts(calls())[0]!.body)).toEqual({
      action: "SUBMIT_POSITION",
      position: "DATA_ERROR",
    });
  });

  it("offers no position form once the bank holds a position", async () => {
    renderSignedIn(<AlertDetailPage />, "CREDIT_OFFICER", bank(POSITIONED));
    await settle();
    expect(screen.queryByTestId("position-form")).toBeNull();
    expect(screen.getByTestId("alert-position")).toHaveTextContent("CONFIRMED_DOUBLE_PLEDGE");
  });

  it.each(["CLEARED", "ESCALATED"])(
    "offers no review action on an alert the registry has marked %s",
    async (status) => {
      renderSignedIn(<AlertDetailPage />, "CREDIT_OFFICER", bank({ ...NEW_ALERT, status }));
      await settle();
      expect(screen.getByTestId("alert-status")).toHaveTextContent(status);
      expect(screen.queryByTestId("start-review")).toBeNull();
      expect(screen.queryByTestId("position-form")).toBeNull();
    },
  );

  it("shows a 403 on a forbidden action with its code and message and keeps the form", async () => {
    const refused = {
      error: { code: "FORBIDDEN", message: "Your role may not do this.", request_id: "r-403" },
    };
    renderSignedIn(<AlertDetailPage />, "CREDIT_OFFICER", bank(REVIEWING, undefined, 403, refused));
    await settle();
    fireEvent.change(screen.getByTestId("position-select"), { target: { value: "DATA_ERROR" } });
    fireEvent.click(screen.getByTestId("submit-position"));
    await settle();
    expect(screen.getByTestId("review-error")).toHaveTextContent("FORBIDDEN");
    expect(screen.getByTestId("review-error")).toHaveTextContent("Your role may not do this.");
    expect(screen.getByTestId("position-form")).toBeInTheDocument();
    expect((screen.getByTestId("position-select") as HTMLSelectElement).value).toBe("DATA_ERROR");
  });

  it("shows a 409 ALERT_TRANSITION_INVALID from START_REVIEW", async () => {
    const conflict = {
      error: {
        code: "ALERT_TRANSITION_INVALID",
        message: "Already reviewing.",
        request_id: "r-409",
      },
    };
    renderSignedIn(<AlertDetailPage />, "ANALYST", bank(NEW_ALERT, undefined, 409, conflict));
    await settle();
    fireEvent.click(screen.getByTestId("start-review"));
    await settle();
    expect(screen.getByTestId("review-error")).toHaveTextContent("ALERT_TRANSITION_INVALID");
    expect(screen.getByTestId("alert-status")).toHaveTextContent("NEW");
  });
});
