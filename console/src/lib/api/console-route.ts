// The browser's call to one of this console's own server routes (SPEC_DECISIONS 69, 105, 112).
// Same origin only: the browser never calls the registry and never holds its key.
import type { ContractError } from "@/components/table/list-state";
import type { OneAnswer } from "@/lib/use-loaded";

/** The answer of one console route, with its status so a 401 can return the page to sign-in. */
export interface OperatorAnswer<Data> extends OneAnswer<Data> {
  status: number;
}

export async function call<Data>(path: string, init?: RequestInit): Promise<OperatorAnswer<Data>> {
  const response = await fetch(path, { credentials: "same-origin", cache: "no-store", ...init });
  if (response.status === 204) return { status: 204 };
  const body: unknown = await response.json().catch(() => undefined);
  if (response.ok) return { status: response.status, data: body as Data };
  const error = (body as { error?: ContractError } | undefined)?.error;
  return { status: response.status, error: error ? { error } : undefined };
}
