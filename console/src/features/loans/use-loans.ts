"use client";

// The loans feature's data hooks (SPEC 7 scene 5; SPEC_DECISIONS 84, 93 to 95): the bank's loans,
// the search by request body, and one loan's lineage, all on the tab's bank through the typed client.
import { useState } from "react";

import type { ContractError, ListPage } from "@/components/table/list-state";
import { useBankSession } from "@/features/auth/session-provider";
import type { components } from "@/generated/bank_agent";
import { isUuid } from "@/lib/format";
import { useLoaded, type Loaded } from "@/lib/use-loaded";
import { usePagedList, type PagedList } from "@/lib/use-paged-list";

export type Loan = components["schemas"]["Loan"];
export type LoanState = components["schemas"]["LoanState"];
export type LoanLineage = components["schemas"]["LoanLineage"];
export type LoanSearchRequest = components["schemas"]["LoanSearchRequest"];

/** The contract's loan states, typed against the generated enum so a contract change fails typecheck. */
export const LOAN_STATES = [
  "PENDING",
  "HELD_LOCAL",
  "LOCKED",
  "CONFLICT",
  "RELEASED",
] as const satisfies readonly LoanState[];
type Missing = Exclude<LoanState, (typeof LOAN_STATES)[number]>;
export const ALL_STATES_LISTED: [Missing] extends [never] ? true : never = true;

/** What the URL asked for. Anything that is not a contract state or a UUID becomes undefined. */
export interface LoanFilter {
  state?: LoanState;
  facilityId?: string;
}

export function parseLoanFilter(state: string | null, facility: string | null): LoanFilter {
  return {
    state: LOAN_STATES.find((s) => s === state),
    facilityId: isUuid(facility) ? facility : undefined,
  };
}

/** The bank's loans in its order, narrowed by the filter (decision 93). */
export function useLoans(filter: LoanFilter): PagedList<Loan> {
  const { client } = useBankSession();
  return usePagedList<Loan>(
    (offset) =>
      client.GET("/v1/loans", {
        params: { query: { state: filter.state, facility_id: filter.facilityId, offset } },
      }),
    `loans#${filter.state ?? ""}#${filter.facilityId ?? ""}`,
  );
}

export type SearchState =
  | { status: "idle" | "searching" }
  | { status: "error"; error?: ContractError }
  | { status: "done"; page: ListPage<Loan> };

/** POST /v1/loans/search; the typed values go in the body and nowhere else (decision 94). */
export function useLoanSearch() {
  const { client } = useBankSession();
  const [state, setState] = useState<SearchState>({ status: "idle" });

  async function search(body: LoanSearchRequest) {
    setState({ status: "searching" });
    try {
      const { data, error } = await client.POST("/v1/loans/search", { body });
      setState(data ? { status: "done", page: data } : { status: "error", error: error?.error });
    } catch {
      setState({ status: "error" });
    }
  }

  return { state, search, clear: () => setState({ status: "idle" }) };
}

/** One loan's lineage as the bank returned it, read once (decision 95). */
export function useLoanLineage(loanId: string): Loaded<LoanLineage> {
  const { client } = useBankSession();
  return useLoaded<LoanLineage>(
    () => client.GET("/v1/loans/{loan_id}/lineage", { params: { path: { loan_id: loanId } } }),
    `lineage#${loanId}`,
  );
}
