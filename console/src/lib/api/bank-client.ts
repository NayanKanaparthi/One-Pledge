import createClient, { type Client } from "openapi-fetch";

import type { paths } from "@/generated/bank_agent";

/** A client for one bank agent, typed by contracts/bank_agent.yaml (SPEC_DECISIONS 14). */
export type BankClient = Client<paths>;

/**
 * Creates the typed client for the bank agent at `baseUrl`. A path, method, parameter or field
 * that is not in the contract fails the type check.
 */
export function createBankClient(baseUrl: string, fetchImpl?: typeof fetch): BankClient {
  return createClient<paths>(fetchImpl ? { baseUrl, fetch: fetchImpl } : { baseUrl });
}

export interface AuthedBankOptions {
  baseUrl: string;
  token: string;
  /** Called after a 401, once the caller's session should be cleared and the tab sent to login. */
  onUnauthorized: () => void;
  fetchImpl?: typeof fetch;
}

/**
 * The client of a signed-in tab (SPEC_DECISIONS 73). The bearer token is added only to requests for
 * the session bank's origin; a request for any other origin is refused before it is sent, so one
 * bank's token never reaches another bank. A 401 answer calls `onUnauthorized`.
 */
export function createAuthedBankClient({
  baseUrl,
  token,
  onUnauthorized,
  fetchImpl,
}: AuthedBankOptions): BankClient {
  const origin = new URL(baseUrl).origin;
  const client = createBankClient(baseUrl, fetchImpl);
  client.use({
    onRequest({ request }) {
      if (new URL(request.url).origin !== origin) {
        throw new Error("Refused: this tab's bank token is only sent to its own bank.");
      }
      request.headers.set("Authorization", `Bearer ${token}`);
      return request;
    },
    onResponse({ response }) {
      if (response.status === 401) onUnauthorized();
      return response;
    },
  });
  return client;
}
