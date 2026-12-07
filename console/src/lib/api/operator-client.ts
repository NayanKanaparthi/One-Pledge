// The operator page's calls to this console's own server routes (SPEC 8.1; SPEC_DECISIONS 20, 105).
// Same origin only: the browser never calls the registry and never holds its key. The session is the
// httpOnly cookie the browser sends by itself; script never reads it.
import type { ContractError } from "@/components/table/list-state";
import type { components } from "@/generated/registry";
import type { OneAnswer } from "@/lib/use-loaded";

export type LedgerEventPage = components["schemas"]["LedgerEventPage"];
export type SignedCheckpoint = components["schemas"]["SignedCheckpoint"];

/** The answer of one console route, with its status so a 401 can return the page to sign-in. */
export interface OperatorAnswer<Data> extends OneAnswer<Data> {
  status: number;
}

async function call<Data>(path: string, init?: RequestInit): Promise<OperatorAnswer<Data>> {
  const response = await fetch(path, { credentials: "same-origin", cache: "no-store", ...init });
  if (response.status === 204) return { status: 204 };
  const body: unknown = await response.json().catch(() => undefined);
  if (response.ok) return { status: response.status, data: body as Data };
  const error = (body as { error?: ContractError } | undefined)?.error;
  return { status: response.status, error: error ? { error } : undefined };
}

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
