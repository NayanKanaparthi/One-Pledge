// The columns of the alerts list, each cell as the bank returned it (SPEC_DECISIONS 89). There is no
// column for another bank because the contract has no such field.
import Link from "next/link";

import type { Column } from "@/components/table/data-table";

import type { Alert } from "./use-alerts";

export const ALERT_COLUMNS: readonly Column<Alert>[] = [
  {
    id: "alert",
    header: "Alert",
    cell: (a) => (
      <Link
        href={`/alerts/${a.alert_id}`}
        className="font-mono text-xs underline"
        data-testid="alert-link"
      >
        {a.alert_id}
      </Link>
    ),
  },
  {
    id: "loan",
    header: "Loan",
    cell: (a) => <span className="font-mono text-xs">{a.loan_id}</span>,
  },
  { id: "role", header: "Role", cell: (a) => <span data-testid="alert-role">{a.role}</span> },
  {
    id: "kind",
    header: "Match",
    cell: (a) => <span data-testid="alert-match-kind">{a.match_kind}</span>,
  },
  {
    id: "basis",
    header: "Basis",
    cell: (a) => <span data-testid="alert-match-basis">{a.match_basis}</span>,
  },
  {
    id: "status",
    header: "Status",
    cell: (a) => <span data-testid="alert-status">{a.status}</span>,
  },
  {
    id: "case",
    header: "Case status",
    cell: (a) => <span data-testid="alert-case-status">{a.case_status}</span>,
  },
  { id: "received", header: "Received at", cell: (a) => a.received_at },
];
