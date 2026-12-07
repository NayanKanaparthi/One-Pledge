// The Auditor screen's call for the ledger headers around a seq (SPEC_DECISIONS 24, 112), through
// this console's own route; the browser never calls the registry.
import type { components } from "@/generated/registry";

import { call } from "./console-route";

export type LedgerHeader = Omit<components["schemas"]["LedgerEvent"], "payload">;
export interface LedgerHeaderPage {
  events: LedgerHeader[];
  head_seq: number;
}

export const ledgerHeaders = (seq: number) =>
  call<LedgerHeaderPage>(`/api/registry/headers?seq=${seq}`);
