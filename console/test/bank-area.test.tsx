// Signed-in pages ask the tab's bank who is signed in, show the role's frame, and send the tab to
// /login without a session or on a 401 (SPEC 6.2; SPEC_DECISIONS 72, 73, 75, 77).
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import BankLayout from "@/app/(bank)/layout";
import HomePage from "@/app/(bank)/page";
import type { ScreenId } from "@/config/roles";
import { ScreenGate } from "@/features/auth/screen-gate";
import { readSession, SESSION_KEY, writeSession } from "@/features/auth/session-store";

import { example, fakeFetch, json } from "./fake-bank";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/" }));

function me(role: string) {
  const body = example("me.response.json") as { user: { role: string } };
  return { ...body, user: { ...body.user, role } };
}

/** The bank as the home sees it: who is signed in, and empty lists for the home's cards. */
function home(role: string) {
  return (request: Request) =>
    new URL(request.url).pathname === "/v1/auth/me"
      ? json(me(role))
      : json({ items: [], total: 0, limit: 50, offset: 0 });
}

function useBank(handler: (request: Request) => Response) {
  const fake = fakeFetch(handler);
  vi.stubGlobal("fetch", fake.fetchImpl);
  return fake.requests;
}

function renderPage(page = <HomePage />) {
  render(<BankLayout>{page}</BankLayout>);
}

describe("signed-in area", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    router.replace.mockReset();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("sends a tab with no session to /login without calling a bank", async () => {
    const requests = useBank(home("ANALYST"));
    renderPage();
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(requests).toEqual([]);
  });

  it("sends a tab with a malformed session to /login", async () => {
    window.sessionStorage.setItem(SESSION_KEY, '{"bank":"ACME","token":"t"}');
    useBank(home("ANALYST"));
    renderPage();
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  });

  it("asks the session bank, with its token, and shows bank, role and email", async () => {
    writeSession({ bank: "NORTHGATE", token: "t-northgate" });
    const requests = useBank(home("ANALYST"));
    renderPage();

    expect(await screen.findByTestId("shell-context")).toHaveTextContent(
      "Northgate Bank · Analyst · analyst@northgate.example",
    );
    expect(screen.getByTestId("home-signed-in")).toHaveTextContent(
      "Signed in to Northgate Bank as Nora Analyst (Analyst).",
    );
    expect(requests[0]).toEqual(
      expect.objectContaining({
        url: "http://127.0.0.1:8102/v1/auth/me",
        authorization: "Bearer t-northgate",
      }),
    );
    // The home's cards ask the same bank, with the same token, for what it already returns.
    for (const request of requests) {
      expect(request.url.startsWith("http://127.0.0.1:8102/v1/")).toBe(true);
      expect(request.authorization).toBe("Bearer t-northgate");
    }
    // Only built screens are linked (SPEC_DECISIONS 76): WP10 built Loans, after Facilities, Tapes, Alerts, Certificates.
    const links = within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("link");
    expect(links.map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["Facilities", "/facilities"],
      ["Tapes", "/tapes"],
      ["Loans", "/loans"],
      ["Alerts", "/alerts"],
      ["Certificates", "/certificates"],
    ]);
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("gives ADMIN, the auditor, no bank data screen in its navigation", async () => {
    writeSession({ bank: "HARBOR", token: "t" });
    useBank(home("ADMIN"));
    renderPage();
    await screen.findByTestId("shell-context");
    // WP13 built the Auditor screen: it is ADMIN's only entry (decision 9).
    const nav = await screen.findByRole("navigation");
    expect(
      within(nav)
        .getAllByRole("link")
        .map((a) => a.textContent),
    ).toEqual(["Auditor"]);
    expect(within(nav).getByRole("link", { name: "Auditor" })).toHaveAttribute("href", "/auditor");
  });

  it.each([
    ["CREDIT_OFFICER", "Credit officer"],
    ["ADMIN", "Auditor"],
  ])("names the role %s from /v1/auth/me", async (role, label) => {
    writeSession({ bank: "NORTHGATE", token: "t" });
    useBank(home(role));
    renderPage();
    expect(await screen.findByTestId("shell-context")).toHaveTextContent(` · ${label} · `);
  });

  it("returns an expired token to /login and clears the session", async () => {
    writeSession({ bank: "HARBOR", token: "expired" });
    const body = { error: { code: "UNAUTHENTICATED", message: "x", request_id: "r" } };
    useBank(() => json(body, 401));
    renderPage();
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(readSession()).toBeNull();
    expect(screen.queryByTestId("shell-context")).toBeNull();
  });

  it("shows the contract error when /v1/auth/me fails otherwise", async () => {
    writeSession({ bank: "HARBOR", token: "t" });
    const body = { error: { code: "INTERNAL_ERROR", message: "Failed.", request_id: "r-9" } };
    useBank(() => json(body, 500));
    renderPage();
    expect(await screen.findByTestId("error-code")).toHaveTextContent("INTERNAL_ERROR");
    expect(readSession()).not.toBeNull();
  });

  it("signs out this tab", async () => {
    writeSession({ bank: "HARBOR", token: "t" });
    useBank(home("ANALYST"));
    renderPage();
    fireEvent.click(await screen.findByTestId("sign-out"));
    expect(readSession()).toBeNull();
    expect(router.replace).toHaveBeenCalledWith("/login");
  });

  it.each<[string, ScreenId, boolean]>([
    ["ADMIN", "loans", false],
    ["ADMIN", "auditor", true],
    ["ANALYST", "loans", true],
    ["ANALYST", "auditor", false],
    ["CREDIT_OFFICER", "alerts", true],
  ])("lets %s see the %s screen: %s", async (role, id, shown) => {
    writeSession({ bank: "HARBOR", token: "t" });
    useBank(home(role));
    renderPage(
      <ScreenGate screen={id}>
        <p data-testid="screen-content">data</p>
      </ScreenGate>,
    );
    await screen.findByTestId("shell-context");
    expect(screen.queryByTestId("screen-content") !== null).toBe(shown);
    expect(screen.queryByTestId("screen-not-available") !== null).toBe(!shown);
  });
});
