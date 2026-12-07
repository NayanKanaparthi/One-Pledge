"use client";

// Search by VIN or lender loan number (SPEC_DECISIONS 94). The typed values go in the POST body
// only: never in a URL, and never repeated in an error message.
import { useState, type FormEvent } from "react";

import type { ListState } from "@/components/table/list-state";
import { ListView } from "@/components/table/list-view";

import { LOAN_COLUMNS } from "./loan-columns";
import { useLoanSearch, type Loan, type LoanSearchRequest, type SearchState } from "./use-loans";

const FIELD =
  "mt-1 block rounded-md border border-border bg-background px-3 py-2 font-mono text-sm focus-visible:outline-2 focus-visible:outline-ring";

function asListState(state: SearchState): ListState<Loan> {
  if (state.status === "done") return { status: "ready", page: state.page };
  if (state.status === "error") return { status: "error", error: state.error };
  return { status: "loading" };
}

export function LoanSearch() {
  const { state, search, clear } = useLoanSearch();
  const [vin, setVin] = useState("");
  const [number, setNumber] = useState("");

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const body: LoanSearchRequest = {};
    if (vin !== "") body.vin = vin;
    if (number !== "") body.lender_loan_number = number;
    if (Object.keys(body).length > 0) void search(body);
  }

  return (
    <section aria-labelledby="search-heading" className="mb-6">
      <h2 id="search-heading" className="mb-2 text-lg font-semibold">
        Search
      </h2>
      <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-4">
        <label className="text-sm">
          VIN
          <input
            className={FIELD}
            data-testid="search-vin"
            value={vin}
            autoComplete="off"
            onChange={(e) => setVin(e.target.value)}
          />
        </label>
        <label className="text-sm">
          Lender loan number
          <input
            className={FIELD}
            data-testid="search-number"
            value={number}
            autoComplete="off"
            onChange={(e) => setNumber(e.target.value)}
          />
        </label>
        <button
          type="submit"
          className="rounded-md border border-border px-3 py-2 text-sm"
          data-testid="search-submit"
        >
          Search
        </button>
        {state.status !== "idle" ? (
          <button
            type="button"
            className="rounded-md border border-border px-3 py-2 text-sm"
            onClick={clear}
          >
            Clear search
          </button>
        ) : null}
      </form>
      {state.status !== "idle" ? (
        <div className="mt-4" data-testid="search-results">
          <ListView
            state={asListState(state)}
            caption="Search results"
            columns={LOAN_COLUMNS}
            rowKey={(l) => l.loan_id}
            emptyMessage="No loan of this bank matches."
            onOffsetChange={() => undefined}
          />
        </div>
      ) : null}
    </section>
  );
}
