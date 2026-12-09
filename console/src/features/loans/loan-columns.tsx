// The columns of the loans table, each cell as the bank returned it (SPEC_DECISIONS 93). The bank's
// own loan values are shown in the page; none of them goes into a URL: the lender loan number links
// to the loan's UUID. One status pill per row: the loan state.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import type { Column } from "@/components/table/data-table";
import { formatCents } from "@/lib/format";

import type { Loan } from "./use-loans";

export const LOAN_COLUMNS: readonly Column<Loan>[] = [
  {
    id: "number",
    header: "Lender loan number",
    cell: (l) => (
      <Link
        href={`/loans/${l.loan_id}`}
        className="op-link font-mono text-[15px]"
        data-testid="loan-link"
        aria-label={`Loan ${l.lender_loan_number}`}
      >
        {l.lender_loan_number}
      </Link>
    ),
  },
  {
    id: "vin",
    header: "VIN",
    cell: (l) => <span className="font-mono">{l.vin}</span>,
  },
  {
    id: "state",
    header: "State",
    cell: (l) => <StatusPill value={l.state} testId="loan-state" />,
  },
  {
    id: "borrower",
    header: "Borrower",
    cell: (l) => <span className="font-mono text-ink-2">{l.borrower_ref}</span>,
  },
  {
    id: "origination",
    header: "Originated",
    cell: (l) => <span className="font-mono">{l.origination_date}</span>,
  },
  {
    id: "original",
    header: "Original amount",
    align: "right",
    cell: (l) => <span className="text-ink-2">{formatCents(l.original_amount_cents)}</span>,
  },
  {
    id: "balance",
    header: "Balance",
    align: "right",
    cell: (l) => formatCents(l.current_balance_cents),
  },
  {
    id: "alerts",
    header: "Open alerts",
    align: "right",
    cell: (l) => <span className="font-mono">{l.open_alert_count}</span>,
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
    hideHeader: true,
    cell: (l) => (
      <input
        type="checkbox"
        aria-label={`Select loan ${l.lender_loan_number}`}
        data-testid="loan-select"
        className="block size-[18px] accent-[var(--accent)]"
        checked={isSelected(l.loan_id)}
        onChange={() => onToggle(l)}
      />
    ),
  };
}
