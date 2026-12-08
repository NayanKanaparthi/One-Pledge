"use client";

// The home's recent tapes (design Home): the first rows of the bank's tape list, newest first as
// the bank orders them, each linking to its progress.
import Link from "next/link";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { DataTable, type Column } from "@/components/table/data-table";
import { LINK } from "@/components/ui/controls";
import { useTapeList, type Tape } from "@/features/tapes/use-tapes";

const SHOWN = 5;

const COLUMNS: readonly Column<Tape>[] = [
  {
    id: "file",
    header: "Tape",
    cell: (t) => (
      <Link
        href={`/tapes/${t.submission_id}`}
        className="op-link font-mono"
        data-testid="tape-link"
      >
        {t.file_name}
      </Link>
    ),
  },
  { id: "kind", header: "Kind", cell: (t) => <Tag value={t.kind} /> },
  {
    id: "status",
    header: "Status",
    cell: (t) => <StatusPill value={t.status} testId="tape-status" />,
  },
  {
    id: "rows",
    header: "Rows",
    align: "right",
    cell: (t) => <span className="font-mono">{t.row_count}</span>,
  },
  { id: "as_of", header: "As of", cell: (t) => <span className="font-mono">{t.as_of_date}</span> },
];

export function HomeTapes() {
  const { state } = useTapeList();
  return (
    <section aria-labelledby="home-tapes">
      <div className="mb-4 flex items-baseline justify-between gap-4">
        <h2 id="home-tapes" className="text-xl leading-7 font-semibold">
          Recent tapes
        </h2>
        <Link href="/tapes" className={LINK}>
          All tapes
        </Link>
      </div>
      {state.status === "loading" ? <LoadingState what="the tapes" /> : null}
      {state.status === "error" ? <ErrorState error={state.error} /> : null}
      {state.status === "ready" ? (
        state.page.items.length === 0 ? (
          <p className="rounded-xl border border-dashed border-line-strong p-7 text-center text-neu">
            This bank has no tape submissions yet.
          </p>
        ) : (
          <DataTable
            caption="Recent tape submissions"
            columns={COLUMNS}
            rows={state.page.items.slice(0, SHOWN)}
            rowKey={(t) => t.submission_id}
          />
        )
      ) : null}
    </section>
  );
}
