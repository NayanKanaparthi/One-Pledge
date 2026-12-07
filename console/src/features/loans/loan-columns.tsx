// The columns of the loans table, each cell as the bank returned it (SPEC_DECISIONS 93). The bank's
// own loan values are shown in the page; none of them goes into a URL.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import type { Column } from "@/components/table/data-table";
import { formatCents } from "@/lib/format";

import type { Loan } from "./use-loans";

export const LOAN_COLUMNS: readonly Column<Loan>[] = [
  {
    id: "loan",
    header: "Loan",
    cell: (l) => (
      <Link
        href={`/loans/${l.loan_id}`}
        className="font-mono text-xs whitespace-nowrap underline"
        data-testid="loan-link"
      >
        {l.loan_id}
      </Link>
    ),
  },
  { id: "number", header: "Lender loan number", cell: (l) => l.lender_loan_number },
  {
    id: "vin",
    header: "VIN",
    cell: (l) => <span className="font-mono text-xs whitespace-nowrap">{l.vin}</span>,
  },
  { id: "borrower", header: "Borrower", cell: (l) => l.borrower_ref },
  {
    id: "origination",
    header: "Originated",
    cell: (l) => <span className="whitespace-nowrap tabular-nums">{l.origination_date}</span>,
  },
  {
    id: "original",
    header: "Original amount",
    align: "right",
    cell: (l) => <span className="whitespace-nowrap">{formatCents(l.original_amount_cents)}</span>,
  },
  {
    id: "balance",
    header: "Balance",
    align: "right",
    cell: (l) => <span className="whitespace-nowrap">{formatCents(l.current_balance_cents)}</span>,
  },
  {
    id: "state",
    header: "State",
    cell: (l) => <StatusPill value={l.state} testId="loan-state" />,
  },
  { id: "alerts", header: "Open alerts", align: "right", cell: (l) => l.open_alert_count },
  {
    id: "updated",
    header: "Updated at",
    cell: (l) => <span className="font-mono text-xs whitespace-nowrap">{l.updated_at}</span>,
  },
];

/**
 * The checkbox column a role that may release puts first (SPEC_DECISIONS 97). It only reports the
 * click; which loans may be released is the bank's answer to the release.
 */
export function selectColumn(
  isSelected: (loanId: string) => boolean,
  onToggle: (loan: Loan) => void,
): Column<Loan> {
  return {
    id: "select",
    header: "Select",
    cell: (l) => (
      <input
        type="checkbox"
        aria-label={`Select loan ${l.loan_id}`}
        data-testid="loan-select"
        className="size-4 accent-[var(--ink)]"
        checked={isSelected(l.loan_id)}
        onChange={() => onToggle(l)}
      />
    ),
  };
}
