// Release by loan id (SPEC 7 scene 7; SPEC_DECISIONS 4, 22, 97, 99): the selection and the panel
// only for a role roles.ts lets release, one POST /v1/releases with exactly three fields, and the
// bank's LOAN_NOT_LOCKED ids.
import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import LoansPage from "@/app/(bank)/loans/page";

import { example, json } from "./fake-bank";
import { HARBOR, notFound, renderSignedIn, TOKEN, type Handler } from "./signed-in";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/loans",
  useSearchParams: () => new URLSearchParams(""),
}));

type Row = Record<string, unknown>;
const BASE = (example("loans.response.json") as { items: Row[] }).items[0]!;
const IDS = ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"];
const LOANS = {
  items: IDS.map((id) => ({ ...BASE, loan_id: id, state: "LOCKED" })),
  total: 2,
  limit: 50,
  offset: 0,
};
const FACILITY = "e8ed64fc-a2ab-5f75-b8b6-81385d74ce5f";
const RELEASED = example("release.response.json") as { submission_id: string };

async function settle(rounds = 12) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((resolve) => setImmediate(resolve));
    });
  }
}

const bank =
  (release: () => Response = () => json(RELEASED, 202)): Handler =>
  (request, url) => {
    if (url.pathname === "/v1/facilities") return json(example("facilities.response.json"));
    if (url.pathname === "/v1/releases") return release();
    if (url.pathname === "/v1/loans") return json(LOANS);
    return notFound();
  };

function fillPanel() {
  fireEvent.change(screen.getByTestId("release-facility"), { target: { value: FACILITY } });
  fireEvent.change(screen.getByTestId("release-date"), { target: { value: "2026-11-12" } });
}

describe("release", () => {
  beforeEach(() => router.push.mockReset());
  afterEach(() => vi.unstubAllGlobals());

  it("shows an analyst no checkbox and no release panel", async () => {
    renderSignedIn(<LoansPage />, "ANALYST", bank());
    await settle();
    expect(screen.getAllByTestId("data-table-row")).toHaveLength(2);
    expect(screen.queryByTestId("loan-select")).toBeNull();
    expect(screen.queryByTestId("select-shown")).toBeNull();
    expect(screen.queryByRole("form", { name: "Release the selected loans" })).toBeNull();
  });

  it("enables Release only with a facility, a date and a selected loan", async () => {
    renderSignedIn(<LoansPage />, "CREDIT_OFFICER", bank());
    await settle();
    const submit = screen.getByTestId("release-submit");
    expect((screen.getByTestId("release-facility") as HTMLSelectElement).value).toBe("");
    expect(submit).toBeDisabled();
    fillPanel();
    expect(submit).toBeDisabled();
    fireEvent.click(screen.getAllByTestId("loan-select")[1]!);
    expect(screen.getByTestId("selected-count")).toHaveTextContent("1 loans selected.");
    expect(submit).toBeEnabled();
  });

  it("sends one POST with exactly facility, loan ids in selection order and date, then opens the tape", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "CREDIT_OFFICER", bank());
    await settle();
    fireEvent.click(screen.getAllByTestId("loan-select")[1]!);
    fireEvent.click(screen.getByTestId("select-shown"));
    fillPanel();
    fireEvent.click(screen.getByTestId("release-submit"));
    fireEvent.click(screen.getByTestId("release-confirm"));
    await settle();
    const posts = calls().filter((c) => c.method === "POST");
    expect(posts).toHaveLength(1);
    expect(posts[0]).toEqual(
      expect.objectContaining({ url: `${HARBOR}/v1/releases`, authorization: `Bearer ${TOKEN}` }),
    );
    expect(JSON.parse(posts[0]!.body)).toEqual({
      facility_id: FACILITY,
      loan_ids: [IDS[1], IDS[0]],
      as_of_date: "2026-11-12",
    });
    expect(router.push).toHaveBeenCalledWith(`/tapes/${RELEASED.submission_id}`);
  });

  it("asks to confirm before it sends: nothing goes out until Confirm release, and Cancel sends nothing", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "CREDIT_OFFICER", bank());
    await settle();
    fireEvent.click(screen.getByTestId("select-shown"));
    fillPanel();
    fireEvent.click(screen.getByTestId("release-submit"));
    await settle();
    const step = screen.getByTestId("release-confirm-step");
    expect(step).toHaveTextContent("Release 2 loans from");
    expect(step).toHaveTextContent("2026-11-12");
    expect(screen.getByTestId("release-confirm")).toHaveFocus();
    expect(screen.getByTestId("release-submit")).toBeDisabled();
    expect(calls().filter((c) => c.method === "POST")).toHaveLength(0);

    fireEvent.click(within(step).getByRole("button", { name: "Cancel" }));
    await settle();
    expect(screen.queryByTestId("release-confirm-step")).toBeNull();
    expect(calls().filter((c) => c.method === "POST")).toHaveLength(0);
    expect(screen.getByTestId("selected-count")).toHaveTextContent("2 loans selected.");

    fireEvent.click(screen.getByTestId("release-submit"));
    fireEvent.click(screen.getByTestId("release-confirm"));
    await settle();
    expect(calls().filter((c) => c.method === "POST")).toHaveLength(1);
  });

  it("drops a removed loan from the request", async () => {
    const { calls } = renderSignedIn(<LoansPage />, "CREDIT_OFFICER", bank());
    await settle();
    fireEvent.click(screen.getByTestId("select-shown"));
    const selected = screen.getByTestId("selected-loans");
    fireEvent.click(within(selected).getAllByTestId("selected-remove")[0]!);
    fillPanel();
    fireEvent.click(screen.getByTestId("release-submit"));
    fireEvent.click(screen.getByTestId("release-confirm"));
    await settle();
    const post = calls().find((c) => c.method === "POST");
    expect(JSON.parse(post!.body).loan_ids).toEqual([IDS[1]]);
  });

  it("lists the ids a LOAN_NOT_LOCKED names, and only UUIDs", async () => {
    const refused = {
      error: {
        code: "LOAN_NOT_LOCKED",
        message: "One or more loans are not locked by this bank in this facility.",
        request_id: "r-409",
        details: [
          { field: "loan_ids", issue: IDS[0] },
          { field: "loan_ids", issue: "../v1/loans" },
        ],
      },
    };
    renderSignedIn(
      <LoansPage />,
      "CREDIT_OFFICER",
      bank(() => json(refused, 409)),
    );
    await settle();
    fireEvent.click(screen.getByTestId("select-shown"));
    fillPanel();
    fireEvent.click(screen.getByTestId("release-submit"));
    fireEvent.click(screen.getByTestId("release-confirm"));
    await settle();
    expect(screen.getByTestId("error-code")).toHaveTextContent("LOAN_NOT_LOCKED");
    const ids = within(screen.getByTestId("not-locked-ids")).getAllByRole("listitem");
    expect(ids.map((li) => li.textContent)).toEqual([IDS[0]]);
    expect(router.push).not.toHaveBeenCalled();
  });
});
