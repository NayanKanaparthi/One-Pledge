"use client";

// Search by VINs or lender loan number (SPEC_DECISIONS 94, 98, 102). Each VIN line is one POST, its
// value in the body only: never in a URL, and never repeated on screen outside the bank's own rows.
// The bank returns one page of at most 50 matches per search, so the results have no pager.
import { useState, type FormEvent, type ReactNode } from "react";

import type { Column } from "@/components/table/data-table";
import type { ListState } from "@/components/table/list-state";
import { ListView } from "@/components/table/list-view";
import { BUTTON, FIELD, GHOST_BUTTON, TEXTAREA } from "@/components/ui/controls";

import { useLoanSearch, type Loan, type LoanSearchRequest, type SearchState } from "./use-loans";
import { cn } from "@/lib/utils";

const LABEL = "flex items-center gap-2 text-sm text-ink-2";

function asListState(state: SearchState): ListState<Loan> {
  if (state.status === "done") return { status: "ready", page: state.page };
  if (state.status === "error") return { status: "error", error: state.error };
  return { status: "loading" };
}

/** One request body per VIN line, each with the loan number if one is typed; or the number alone. */
export function searchBodies(vins: string, number: string): LoanSearchRequest[] {
  const lines = vins
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
  const extra: LoanSearchRequest = number !== "" ? { lender_loan_number: number } : {};
  if (lines.length === 0) return number !== "" ? [extra] : [];
  return lines.map((vin) => ({ vin, ...extra }));
}

export interface LoanSearchProps {
  columns: readonly Column<Loan>[];
  /** Present for a role that may release: adds every loan found to the selection. */
  onSelectAll?: (loans: readonly Loan[]) => void;
  /** The state and facility filters, shown in the same bar before the search fields. */
  filters?: ReactNode;
}

export function LoanSearch({ columns, onSelectAll, filters }: LoanSearchProps) {
  const { state, search, clear } = useLoanSearch();
  const [vins, setVins] = useState("");
  const [number, setNumber] = useState("");

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const bodies = searchBodies(vins, number);
    if (bodies.length > 0) void search(bodies);
  }

  return (
    <section aria-labelledby="search-heading" className="mb-6">
      <h2 id="search-heading" className="sr-only">
        Filter and search
      </h2>
      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-line bg-surface p-2 pl-4">
        {filters}
        <form onSubmit={onSubmit} className="flex flex-1 flex-wrap items-center gap-3">
          <label className={cn(LABEL, "min-w-60 flex-1")}>
            <span className="sr-only">VINs, one per line</span>
            <textarea
              className={cn(TEXTAREA, "min-h-10 resize-y py-[7px] font-mono")}
              data-testid="search-vin"
              rows={1}
              placeholder="VINs, one per line"
              value={vins}
              autoComplete="off"
              spellCheck={false}
              onChange={(e) => setVins(e.target.value)}
            />
          </label>
          <label className={LABEL}>
            <span className="sr-only">Lender loan number</span>
            <input
              className={cn(FIELD, "w-48 font-mono")}
              placeholder="Lender loan number"
              data-testid="search-number"
              value={number}
              autoComplete="off"
              onChange={(e) => setNumber(e.target.value)}
            />
          </label>
          <button type="submit" className={BUTTON} data-testid="search-submit">
            {state.status === "searching" ? "Searching" : "Search"}
          </button>
          {state.status !== "idle" ? (
            <button type="button" className={GHOST_BUTTON} onClick={clear}>
              Clear search
            </button>
          ) : null}
        </form>
      </div>
      {state.status !== "idle" ? (
        <div className="mt-4" data-testid="search-results">
          {state.status === "done" ? (
            <div className="mb-3 flex flex-wrap items-center gap-4 text-sm">
              <p data-testid="search-summary">
                {state.page.total} loans found, {state.missed} searches found no loan.
              </p>
              {state.capped.map((c) => (
                <p key={c.search} data-testid="search-capped">
                  {state.searches > 1 ? `Search ${c.search}: first` : "First"} {c.shown} of{" "}
                  {c.total} matches. The bank returns at most 50 loans per search.
                </p>
              ))}
              {onSelectAll && state.page.items.length > 0 ? (
                <button
                  type="button"
                  className={BUTTON}
                  data-testid="select-results"
                  onClick={() => onSelectAll(state.page.items)}
                >
                  Select all found
                </button>
              ) : null}
            </div>
          ) : null}
          <ListView
            state={asListState(state)}
            caption="Search results"
            columns={columns}
            rowKey={(l) => l.loan_id}
            emptyMessage="No loan of this bank matches."
          />
        </div>
      ) : null}
    </section>
  );
}
