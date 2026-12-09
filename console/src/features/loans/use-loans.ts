"use client";

// The loans feature's data hooks (SPEC 7 scenes 5, 7, 8; SPEC_DECISIONS 84, 93 to 95, 97 to 100): the
// bank's loans, the search by request body, one loan's lineage and the release, all on the tab's
// bank through the typed client.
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
export type ReleaseRequest = components["schemas"]["ReleaseRequest"];
type BankError = components["schemas"]["ErrorResponse"]["error"];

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
  /** Only loans that appeared on this tape (bank_agent.yaml `submission_id`; decision 100). */
  submissionId?: string;
}

export function parseLoanFilter(
  state: string | null,
  facility: string | null,
  submission: string | null = null,
): LoanFilter {
  return {
    state: LOAN_STATES.find((s) => s === state),
    facilityId: isUuid(facility) ? facility : undefined,
    submissionId: isUuid(submission) ? submission : undefined,
  };
}

/** The bank's loans in its order, narrowed by the filter (decision 93). */
export function useLoans(filter: LoanFilter): PagedList<Loan> {
  const { client } = useBankSession();
  return usePagedList<Loan>(
    (offset) =>
      client.GET("/v1/loans", {
        params: {
          query: {
            state: filter.state,
            facility_id: filter.facilityId,
            submission_id: filter.submissionId,
            offset,
          },
        },
      }),
    `loans#${filter.state ?? ""}#${filter.facilityId ?? ""}#${filter.submissionId ?? ""}`,
  );
}

/** A search whose matches the bank cut to its first page: `shown` rows of `total` (decision 102). */
export interface CappedSearch {
  /** The search's place in the order sent, from 1. */
  search: number;
  shown: number;
  total: number;
}

export type SearchState =
  | { status: "idle" | "searching" }
  | { status: "error"; error?: ContractError }
  | {
      status: "done";
      page: ListPage<Loan>;
      missed: number;
      searches: number;
      capped: readonly CappedSearch[];
    };

/**
 * One `POST /v1/loans/search` per request, one after another; the typed values go in the bodies and
 * nowhere else (decisions 94, 98). The loans found are kept in request order, each loan once;
 * `missed` is the number of requests that found none; `capped` names each request whose `total` the
 * bank reported above the rows it returned (at most 50, decision 102). The first failure stops.
 */
export function useLoanSearch() {
  const { client } = useBankSession();
  const [state, setState] = useState<SearchState>({ status: "idle" });

  async function search(bodies: readonly LoanSearchRequest[]) {
    setState({ status: "searching" });
    const found = new Map<string, Loan>();
    const capped: CappedSearch[] = [];
    let missed = 0;
    try {
      for (const [index, body] of bodies.entries()) {
        const { data, error } = await client.POST("/v1/loans/search", { body });
        if (!data) return setState({ status: "error", error: error?.error });
        if (data.items.length === 0) missed += 1;
        if (data.total > data.items.length) {
          capped.push({ search: index + 1, shown: data.items.length, total: data.total });
        }
        for (const loan of data.items) if (!found.has(loan.loan_id)) found.set(loan.loan_id, loan);
      }
    } catch {
      return setState({ status: "error" });
    }
    const items = [...found.values()];
    setState({
      status: "done",
      page: { items, total: items.length, limit: Math.max(items.length, 1), offset: 0 },
      missed,
      searches: bodies.length,
      capped,
    });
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

export type ReleaseState =
  { status: "idle" | "submitting" } | { status: "error"; error?: BankError };

/**
 * `POST /v1/releases` with exactly the facility, the loan ids and the as-of date (decision 99).
 * Resolves to the new RELEASE submission's id on 202; the bank decides whether the loans may go.
 */
export function useRelease() {
  const { client } = useBankSession();
  const [state, setState] = useState<ReleaseState>({ status: "idle" });

  async function release(body: ReleaseRequest) {
    setState({ status: "submitting" });
    try {
      const { data, error } = await client.POST("/v1/releases", { body });
      if (data) {
        setState({ status: "idle" });
        return data.submission_id;
      }
      setState({ status: "error", error: error?.error });
    } catch {
      setState({ status: "error" });
    }
    return undefined;
  }

  return { state, release };
}
