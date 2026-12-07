// Renders a page inside the real signed-in frame (SessionProvider, GET /v1/auth/me) with a fake bank
// that answers /v1/auth/me for `role` and passes every other request to `handler`.
import { render } from "@testing-library/react";
import { cloneElement, type ReactElement } from "react";
import { vi } from "vitest";

import BankLayout from "@/app/(bank)/layout";
import { writeSession } from "@/features/auth/session-store";

import { example, fakeFetch, json } from "./fake-bank";

export const TOKEN = "t-harbor";
export const HARBOR = "http://127.0.0.1:8101";
export const NORTHGATE = "http://127.0.0.1:8102";
export const CALDER = "http://127.0.0.1:8103";

type TabBank = "HARBOR" | "NORTHGATE" | "CALDER";

export type Handler = (request: Request, url: URL) => Response | Promise<Response>;

function me(role: string) {
  const body = example("me.response.json") as { user: { role: string } };
  return { ...body, user: { ...body.user, role } };
}

/** Signs a tab in to `bank` (Harbor unless named) and renders `page` in the signed-in frame. */
export function renderSignedIn(
  page: ReactElement,
  role: string,
  handler: Handler,
  bank: TabBank = "HARBOR",
) {
  window.sessionStorage.clear();
  writeSession({ bank, token: bank === "HARBOR" ? TOKEN : `t-${bank.toLowerCase()}` });
  const fake = fakeFetch((request) => {
    const url = new URL(request.url);
    return url.pathname === "/v1/auth/me" ? json(me(role)) : handler(request, url);
  });
  vi.stubGlobal("fetch", fake.fetchImpl);
  const view = render(<BankLayout>{page}</BankLayout>);
  /** Every request but the sign-in check, in the order sent. */
  return {
    unmount: () => view.unmount(),
    /** Renders the same page element again, for a page that reads a changed route parameter. */
    rerender: () => view.rerender(<BankLayout>{cloneElement(page)}</BankLayout>),
    calls: () => fake.requests.filter((r) => !r.url.endsWith("/v1/auth/me")),
  };
}

export function notFound(): Response {
  return json({ error: { code: "NOT_FOUND", message: "Not found.", request_id: "r-404" } }, 404);
}
