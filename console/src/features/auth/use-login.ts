"use client";

// The login hook: the browser calls the chosen bank's POST /v1/auth/login itself (SPEC 6.2;
// SPEC_DECISIONS 8, 74) and keeps the token in this tab (SPEC_DECISIONS 72).
import { useState } from "react";

import type { Bank } from "@/config/banks";
import { createBankClient } from "@/lib/api/bank-client";

import { writeSession } from "./session-store";

export type LoginState =
  | { status: "idle" | "submitting" }
  | { status: "error"; code?: string; message: string; retryAfterSeconds?: number };

const NO_ANSWER = "The bank did not answer. Try again in a moment.";

function retryAfter(response: Response): number | undefined {
  const seconds = Number(response.headers.get("Retry-After"));
  return Number.isInteger(seconds) && seconds > 0 ? seconds : undefined;
}

export function useLogin() {
  const [state, setState] = useState<LoginState>({ status: "idle" });

  /** Signs in to `bank`; true when this tab now holds that bank's session. */
  async function login(bank: Bank, email: string, password: string): Promise<boolean> {
    setState({ status: "submitting" });
    try {
      const { data, error, response } = await createBankClient(bank.baseUrl).POST(
        "/v1/auth/login",
        { body: { email, password } },
      );
      if (data) {
        writeSession({ bank: bank.code, token: data.access_token });
        setState({ status: "idle" });
        return true;
      }
      setState({
        status: "error",
        code: error?.error.code,
        message: error?.error.message ?? NO_ANSWER,
        retryAfterSeconds: response.status === 429 ? retryAfter(response) : undefined,
      });
    } catch {
      setState({ status: "error", message: NO_ANSWER });
    }
    return false;
  }

  return { state, login };
}
