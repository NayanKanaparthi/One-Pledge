"use client";

// The Loans screen (SPEC 7 scene 5; SPEC_DECISIONS 93 to 95): this bank's loans with a state and a
// facility filter held in the URL, and a search by request body. It shows what the bank returns.
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { ListView } from "@/components/table/list-view";

import { LOAN_COLUMNS } from "./loan-columns";
import { LoanFilters } from "./loan-filters";
import { LoanSearch } from "./loan-search";
import { parseLoanFilter, useLoans, type LoanFilter } from "./use-loans";

export function LoansScreen() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const filter = parseLoanFilter(params.get("state"), params.get("facility"));
  const { state, setOffset } = useLoans(filter);

  function change(next: LoanFilter) {
    const query = new URLSearchParams();
    if (next.state) query.set("state", next.state);
    if (next.facilityId) query.set("facility", next.facilityId);
    const text = query.toString();
    router.replace(text ? `${pathname}?${text}` : pathname);
  }

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Loans</h1>
      <p className="mt-2 mb-4 max-w-prose text-muted-foreground">
        This bank&apos;s loans as the bank holds them.
      </p>
      <LoanSearch />
      <LoanFilters filter={filter} onChange={change} />
      <ListView
        state={state}
        caption="Loans"
        columns={LOAN_COLUMNS}
        rowKey={(l) => l.loan_id}
        emptyMessage="This bank has no loan in this state."
        onOffsetChange={setOffset}
      />
    </>
  );
}
