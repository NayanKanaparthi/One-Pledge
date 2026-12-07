"use client";

// The Loans screen (SPEC 7 scenes 5, 7, 8; SPEC_DECISIONS 93 to 95, 97 to 100): this bank's loans
// with state, facility and tape filters held in the URL, a search by request body, and for a credit
// officer a selection and the release panel. It shows what the bank returns.
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { ListView } from "@/components/table/list-view";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";

import { LOAN_COLUMNS, selectColumn } from "./loan-columns";
import { LoanFilters } from "./loan-filters";
import { LoanSearch } from "./loan-search";
import { ReleasePanel } from "./release-panel";
import { parseLoanFilter, useLoans, type Loan, type LoanFilter } from "./use-loans";

/** The selection in the order loans were ticked; it survives paging, filters and searches. */
function useSelection() {
  const [selected, setSelected] = useState<ReadonlyMap<string, Loan>>(new Map());
  const update = (change: (next: Map<string, Loan>) => void) =>
    setSelected((last) => {
      const next = new Map(last);
      change(next);
      return next;
    });
  return {
    loans: [...selected.values()],
    has: (id: string) => selected.has(id),
    toggle: (loan: Loan) =>
      update((m) => (m.has(loan.loan_id) ? m.delete(loan.loan_id) : m.set(loan.loan_id, loan))),
    addAll: (loans: readonly Loan[]) =>
      update((m) => loans.forEach((l) => m.has(l.loan_id) || m.set(l.loan_id, l))),
    remove: (id: string) => update((m) => m.delete(id)),
    clear: () => setSelected(new Map()),
  };
}

export function LoansScreen() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const { role } = useBankSession();
  const filter = parseLoanFilter(
    params.get("state"),
    params.get("facility"),
    params.get("submission"),
  );
  const { state, setOffset } = useLoans(filter);
  const selection = useSelection();
  const mayRelease = canDo(role, "RELEASE_LOANS");
  const columns = mayRelease
    ? [selectColumn(selection.has, selection.toggle), ...LOAN_COLUMNS]
    : LOAN_COLUMNS;

  function change(next: LoanFilter) {
    const query = new URLSearchParams();
    if (next.state) query.set("state", next.state);
    if (next.facilityId) query.set("facility", next.facilityId);
    if (next.submissionId) query.set("submission", next.submissionId);
    const text = query.toString();
    router.replace(text ? `${pathname}?${text}` : pathname);
  }

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Loans</h1>
      <p className="mt-2 mb-4 max-w-prose text-muted-foreground">
        This bank&apos;s loans as the bank holds them.
      </p>
      {mayRelease ? (
        <ReleasePanel
          selected={selection.loans}
          onRemove={selection.remove}
          onClear={selection.clear}
        />
      ) : null}
      <LoanSearch columns={columns} onSelectAll={mayRelease ? selection.addAll : undefined} />
      <LoanFilters filter={filter} onChange={change} />
      {filter.submissionId ? (
        <p className="mb-4 text-sm" data-testid="filter-submission">
          Only loans that appeared on tape{" "}
          <Link
            href={`/tapes/${filter.submissionId}/items`}
            className="font-mono text-xs underline"
          >
            {filter.submissionId}
          </Link>
          .{" "}
          <button
            type="button"
            className="underline"
            onClick={() => change({ ...filter, submissionId: undefined })}
          >
            Show loans of every tape
          </button>
        </p>
      ) : null}
      {mayRelease && state.status === "ready" && state.page.items.length > 0 ? (
        <button
          type="button"
          className="mb-2 rounded-md border border-border px-3 py-2 text-sm"
          data-testid="select-shown"
          onClick={() => selection.addAll(state.page.items)}
        >
          Select all shown
        </button>
      ) : null}
      <ListView
        state={state}
        caption="Loans"
        columns={columns}
        rowKey={(l) => l.loan_id}
        emptyMessage="This bank has no loan in this state."
        onOffsetChange={setOffset}
      />
    </>
  );
}
