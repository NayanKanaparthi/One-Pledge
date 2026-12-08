// The columns of the alerts list, each cell as the bank returned it (SPEC_DECISIONS 89, 148). One
// status pill per row: the alert status. Match kind and basis read as one tag, the role as a tag,
// the case status as plain mono. There is no column for another bank: the contract has no such field.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import type { Column } from "@/components/table/data-table";
import { formatTime } from "@/lib/format";

import type { Alert } from "./use-alerts";

/** Match kind and basis in one tag, each part keeping its own test id. */
export function MatchTag({ alert, prefix }: { alert: Alert; prefix: string }) {
  return (
    <Tag>
      <span data-testid={`${prefix}match-kind`}>{alert.match_kind}</span>
      <span aria-hidden="true">·</span>
      <span className="sr-only">, </span>
      <span data-testid={`${prefix}match-basis`}>{alert.match_basis}</span>
    </Tag>
  );
}

function ShortId({ value }: { value: string }) {
  return (
    <span className="font-mono" title={value}>
      <span aria-hidden="true">
        {value.slice(0, 8)}…{value.slice(-8)}
      </span>
      <span className="sr-only">{value}</span>
    </span>
  );
}

export const ALERT_COLUMNS: readonly Column<Alert>[] = [
  {
    id: "status",
    header: "Status",
    cell: (a) => <StatusPill value={a.status} testId="alert-status" />,
  },
  { id: "match", header: "Match", cell: (a) => <MatchTag alert={a} prefix="alert-" /> },
  { id: "loan", header: "Loan", cell: (a) => <ShortId value={a.loan_id} /> },
  { id: "role", header: "Role", cell: (a) => <Tag value={a.role} testId="alert-role" /> },
  {
    id: "case",
    header: "Case",
    cell: (a) => (
      <span className="font-mono text-[13px]" data-testid="alert-case-status">
        {a.case_status}
      </span>
    ),
  },
  {
    id: "received",
    header: "Received",
    cell: (a) => <span className="font-mono">{formatTime(a.received_at)}</span>,
  },
  {
    id: "open",
    header: "Open",
    hideHeader: true,
    cell: (a) => (
      <Link
        href={`/alerts/${a.alert_id}`}
        className="op-link font-semibold"
        data-testid="alert-link"
        aria-label={`Open alert ${a.alert_id}`}
      >
        Open
      </Link>
    ),
  },
];
