// The operator page's calls to this console's own server routes (SPEC 8.1; SPEC_DECISIONS 20, 105).
// Same origin only: the browser never calls the registry and never holds its key. The session is the
// httpOnly cookie the browser sends by itself; script never reads it.
import type { components } from "@/generated/registry";

import { call } from "./console-route";

export type { OperatorAnswer } from "./console-route";

export type LedgerEventPage = components["schemas"]["LedgerEventPage"];
export type SignedCheckpoint = components["schemas"]["SignedCheckpoint"];

export const operatorClient = {
  ledger: () => call<LedgerEventPage>("/api/registry/ledger"),
  checkpoint: () => call<SignedCheckpoint>("/api/registry/checkpoint"),
  signIn: (password: string) =>
    call<never>("/api/operator/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    }),
  signOut: () => call<never>("/api/operator/session", { method: "DELETE" }),
};
