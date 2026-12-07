import createClient, { type Client } from "openapi-fetch";

import type { paths } from "@/generated/bank_agent";

/** A client for one bank agent, typed by contracts/bank_agent.yaml (SPEC_DECISIONS 14). */
export type BankClient = Client<paths>;

/**
 * Creates the typed client for the bank agent at `baseUrl`. A path, method, parameter or field
 * that is not in the contract fails the type check. The bearer token is added by the auth feature.
 */
export function createBankClient(baseUrl: string, fetchImpl?: typeof fetch): BankClient {
  return createClient<paths>(fetchImpl ? { baseUrl, fetch: fetchImpl } : { baseUrl });
}
