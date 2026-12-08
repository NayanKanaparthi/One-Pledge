// The columns of a tape's row outcomes, each cell as the bank returned it (SPEC_DECISIONS 86). A
// row cleaning rejected has no loan and still lists its issues.
import Link from "next/link";
import type { ReactNode } from "react";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import type { Column } from "@/components/table/data-table";
import { MonoValue } from "@/components/value/mono-value";

import type { TapeItem } from "./use-tapes";

const NONE = <span className="text-ink-2">none</span>;

function list<Entry>(
  entries: readonly Entry[],
  show: (entry: Entry) => string,
  testId: string,
): ReactNode {
  if (entries.length === 0) return NONE;
  return (
    <ul className="space-y-0.5 py-2 font-mono text-[13px] leading-[18px]" data-testid={testId}>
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
    cell: (i) => <Tag value={i.disposition} testId="item-disposition" />,
  },
  {
    id: "loan",
    header: "Loan",
    cell: (i) =>
      i.loan_id ? (
        <MonoValue value={i.loan_id} label={`loan id of row ${i.row_number}`} truncate />
      ) : (
        NONE
      ),
  },
  {
    id: "state",
    header: "Loan state",
    cell: (i) =>
      i.loan_state ? (
        <StatusPill value={i.loan_state} testId="item-loan-state" />
      ) : (
        <span data-testid="item-loan-state">{NONE}</span>
      ),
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
      <span
        data-testid="item-registry"
        className="inline-flex items-center gap-1 whitespace-nowrap"
      >
        {i.registry ? (
          <>
            {i.registry.result ? <Tag value={i.registry.result} /> : "no answer yet"}
            {i.registry.match_kind ? (
              <>
                <span className="sr-only">, </span>
                <Tag value={i.registry.match_kind} />
              </>
            ) : null}
          </>
        ) : (
          NONE
        )}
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
          className="op-link font-mono"
          data-testid="item-certificate"
          title={i.registry.certificate_id}
        >
          {i.registry.certificate_id.slice(0, 8)}…{i.registry.certificate_id.slice(-9)}
          <span className="sr-only">, certificate {i.registry.certificate_id}</span>
        </Link>
      ) : (
        NONE
      ),
  },
];
