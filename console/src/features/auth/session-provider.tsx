"use client";

// The signed-in tab: reads the tab's bank session, asks that bank who is signed in
// (GET /v1/auth/me) and gives pages the user, bank, role and the authed client (SPEC 6.2;
// SPEC_DECISIONS 72, 73, 75). No session or a 401 sends the tab to /login.
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { bankByCode } from "@/config/banks";
import type { Role } from "@/config/roles";
import type { components } from "@/generated/bank_agent";
import { createAuthedBankClient, type BankClient } from "@/lib/api/bank-client";

import { clearSession, readSession } from "./session-store";

type ErrorBody = components["schemas"]["ErrorResponse"]["error"];

export interface SignedIn {
  user: components["schemas"]["User"];
  bank: components["schemas"]["BankInfo"];
  role: Role;
  client: BankClient;
  signOut: () => void;
}

export type SessionState =
  | { status: "loading" }
  | { status: "error"; error?: ErrorBody }
  | { status: "ready"; session: SignedIn };

const SessionContext = createContext<SignedIn | null>(null);

/** The signed-in tab's user, bank, role and client. Only inside a ready SessionProvider. */
export function useBankSession(): SignedIn {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useBankSession is used outside a signed-in page.");
  return session;
}

export function useSessionState(): SessionState {
  const router = useRouter();
  const [state, setState] = useState<SessionState>({ status: "loading" });

  useEffect(() => {
    let active = true;
    const toLogin = () => {
      clearSession();
      router.replace("/login");
    };
    const stored = readSession();
    const bank = stored ? bankByCode(stored.bank) : undefined;
    if (!stored || !bank) {
      toLogin();
      return;
    }
    const client = createAuthedBankClient({
      baseUrl: bank.baseUrl,
      token: stored.token,
      onUnauthorized: toLogin,
    });
    client.GET("/v1/auth/me").then(
      ({ data, error, response }) => {
        if (!active || response.status === 401) return;
        if (data) {
          const session = { ...data, role: data.user.role, client, signOut: toLogin };
          setState({ status: "ready", session });
        } else {
          setState({ status: "error", error: error?.error });
        }
      },
      () => active && setState({ status: "error" }),
    );
    return () => {
      active = false;
    };
  }, [router]);

  return state;
}

export function SessionProvider({ session, children }: { session: SignedIn; children: ReactNode }) {
  const value = useMemo(() => session, [session]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
