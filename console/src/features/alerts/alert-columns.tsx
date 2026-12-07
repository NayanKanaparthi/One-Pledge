// The columns of the alerts list, each cell as the bank returned it (SPEC_DECISIONS 89). There is no
// column for another bank because the contract has no such field.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import type { Column } from "@/components/table/data-table";

import type { Alert } from "./use-alerts";

export const ALERT_COLUMNS: readonly Column<Alert>[] = [
  {
    id: "alert",
    header: "Alert",
    cell: (a) => (
      <Link
        href={`/alerts/${a.alert_id}`}
        className="font-mono text-xs whitespace-nowrap underline"
        data-testid="alert-link"
      >
        {a.alert_id}
      </Link>
    ),
  },
  {
    id: "loan",
    header: "Loan",
    cell: (a) => <span className="font-mono text-xs whitespace-nowrap">{a.loan_id}</span>,
  },
  { id: "role", header: "Role", cell: (a) => <Tag value={a.role} testId="alert-role" /> },
  {
    id: "kind",
    header: "Match",
    cell: (a) => <StatusPill value={a.match_kind} testId="alert-match-kind" />,
  },
  {
    id: "basis",
    header: "Basis",
    cell: (a) => <Tag value={a.match_basis} testId="alert-match-basis" />,
  },
  {
    id: "status",
    header: "Status",
    cell: (a) => <StatusPill value={a.status} testId="alert-status" />,
  },
  {
    id: "case",
    header: "Case status",
    cell: (a) => <StatusPill value={a.case_status} testId="alert-case-status" />,
  },
  {
    id: "received",
    header: "Received at",
    cell: (a) => <span className="font-mono text-xs whitespace-nowrap">{a.received_at}</span>,
  },
];
