// The login page signs in to the chosen bank from the browser and shows the contract errors
// (SPEC 6.2; SPEC_DECISIONS 8, 72, 74).
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/app/login/page";
import { readSession } from "@/features/auth/session-store";

import { example, fakeFetch, json } from "./fake-bank";

const router = { push: vi.fn(), replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/login" }));

const PASSWORD = "typed-password-123";

function signIn(bank: string, email: string) {
  render(<LoginPage />);
  fireEvent.click(screen.getByTestId(`login-bank-${bank}`));
  fireEvent.change(screen.getByTestId("login-email"), { target: { value: email } });
  fireEvent.change(screen.getByTestId("login-password"), { target: { value: PASSWORD } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

function useBank(handler: (request: Request) => Response) {
  const fake = fakeFetch(handler);
  vi.stubGlobal("fetch", fake.fetchImpl);
  return fake.requests;
}

describe("login page", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    router.push.mockReset();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("renders inside the shared layout with a labelled form", () => {
    render(<LoginPage />);
    expect(
      within(screen.getByRole("main")).getByRole("heading", {
        level: 1,
        name: "Sign in to a bank",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Bank" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("calls only the chosen bank, stores its token in this tab and opens the home page", async () => {
    const requests = useBank(() => json(example("login.response.json")));
    signIn("NORTHGATE", "analyst@northgate.example");

    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/"));
    expect(requests).toHaveLength(1);
    expect(requests[0]?.url).toBe("http://127.0.0.1:8102/v1/auth/login");
    expect(requests[0]?.method).toBe("POST");
    expect(requests[0]?.authorization).toBeNull();
    expect(JSON.parse(requests[0]?.body ?? "")).toEqual({
      email: "analyst@northgate.example",
      password: PASSWORD,
    });
    const token = (example("login.response.json") as { access_token: string }).access_token;
    expect(readSession()).toEqual({ bank: "NORTHGATE", token });
  });

  it("shows INVALID_CREDENTIALS, keeps bank and email and clears the password", async () => {
    useBank(() => json(example("login.error.invalid_credentials.json"), 401));
    signIn("CALDER", "analyst@calder.example");

    expect(await screen.findByTestId("login-error-code")).toHaveTextContent("INVALID_CREDENTIALS");
    expect(screen.getByTestId("login-error-message")).toHaveTextContent(
      "The email or password is incorrect.",
    );
    expect(screen.getByTestId("login-bank-CALDER")).toBeChecked();
    expect(screen.getByTestId("login-email")).toHaveValue("analyst@calder.example");
    expect(screen.getByTestId("login-password")).toHaveValue("");
    expect(screen.getByRole("alert")).not.toHaveTextContent(PASSWORD);
    expect(screen.getByRole("alert")).not.toHaveTextContent("analyst@calder.example");
    expect(router.push).not.toHaveBeenCalled();
    expect(readSession()).toBeNull();
  });

  it("shows the wait from Retry-After on a 429", async () => {
    const body = {
      error: { code: "LOGIN_RATE_LIMITED", message: "Too many attempts.", request_id: "r-1" },
    };
    useBank(() => json(body, 429, { "Retry-After": "120" }));
    signIn("HARBOR", "analyst@harbor.example");

    expect(await screen.findByTestId("login-retry-after")).toHaveTextContent(
      "Too many failed sign-ins. Try again in 120 seconds.",
    );
    expect(screen.getByTestId("login-error-code")).toHaveTextContent("LOGIN_RATE_LIMITED");
    expect(readSession()).toBeNull();
  });

  it("shows a 422 code and a bank that did not answer", async () => {
    const body = { error: { code: "VALIDATION_ERROR", message: "Invalid.", request_id: "r-2" } };
    useBank(() => json(body, 422));
    signIn("HARBOR", "analyst@harbor.example");
    expect(await screen.findByTestId("login-error-code")).toHaveTextContent("VALIDATION_ERROR");

    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("Failed to fetch")));
    fireEvent.change(screen.getByTestId("login-password"), { target: { value: PASSWORD } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() =>
      expect(screen.getByTestId("login-error-message")).toHaveTextContent(
        "The bank did not answer.",
      ),
    );
    expect(screen.queryByTestId("login-error-code")).toBeNull();
  });
});
