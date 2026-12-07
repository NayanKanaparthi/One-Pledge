// The columns of a tape's row outcomes, each cell as the bank returned it (SPEC_DECISIONS 86). A
// row cleaning rejected has no loan and still lists its issues.
import Link from "next/link";
import type { ReactNode } from "react";

import type { Column } from "@/components/table/data-table";

import type { TapeItem } from "./use-tapes";

const NONE = <span className="text-muted-foreground">none</span>;

function list<Entry>(
  entries: readonly Entry[],
  show: (entry: Entry) => string,
  testId: string,
): ReactNode {
  if (entries.length === 0) return NONE;
  return (
    <ul className="space-y-0.5" data-testid={testId}>
      {entries.map((entry, index) => (
        <li key={index}>{show(entry)}</li>
      ))}
    </ul>
  );
}

export const ITEM_COLUMNS: readonly Column<TapeItem>[] = [
  { id: "row", header: "Row", align: "right", cell: (i) => i.row_number },
  {
    id: "disposition",
    header: "Disposition",
    cell: (i) => <span data-testid="item-disposition">{i.disposition}</span>,
  },
  {
    id: "loan",
    header: "Loan",
    cell: (i) => (i.loan_id ? <span className="font-mono text-xs">{i.loan_id}</span> : NONE),
  },
  {
    id: "state",
    header: "Loan state",
    cell: (i) => <span data-testid="item-loan-state">{i.loan_state ?? NONE}</span>,
  },
  {
    id: "issues",
    header: "Cleaning issues",
    cell: (i) => list(i.issues, (n) => `${n.field}: ${n.problem}, ${n.action}`, "item-issues"),
  },
  {
    id: "checks",
    header: "Checks",
    cell: (i) => list(i.checks, (c) => `${c.check_type}: ${c.result}`, "item-checks"),
  },
  {
    id: "registry",
    header: "Registry answer",
    cell: (i) => (
      <span data-testid="item-registry">
        {i.registry
          ? `${i.registry.result ?? "no answer yet"}${i.registry.match_kind ? `, ${i.registry.match_kind}` : ""}`
          : NONE}
      </span>
    ),
  },
  {
    id: "certificate",
    header: "Certificate",
    cell: (i) =>
      i.registry?.certificate_id ? (
        <Link
          href={`/certificates/${i.registry.certificate_id}`}
          className="font-mono text-xs underline"
          data-testid="item-certificate"
        >
          {i.registry.certificate_id}
        </Link>
      ) : (
        NONE
      ),
  },
];
