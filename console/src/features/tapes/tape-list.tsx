"use client";

// This bank's tape submissions, newest first as the bank orders them, each linking to its progress.
import Link from "next/link";

import type { Column } from "@/components/table/data-table";
import { ListView } from "@/components/table/list-view";

import { useTapeList, type Tape } from "./use-tapes";

const COLUMNS: readonly Column<Tape>[] = [
  {
    id: "file",
    header: "File",
    cell: (t) => (
      <Link href={`/tapes/${t.submission_id}`} className="underline" data-testid="tape-link">
        {t.file_name}
      </Link>
    ),
  },
  { id: "kind", header: "Kind", cell: (t) => t.kind },
  { id: "as_of", header: "As of", cell: (t) => t.as_of_date },
  {
    id: "status",
    header: "Status",
    cell: (t) => <span data-testid="tape-status">{t.status}</span>,
  },
  { id: "rows", header: "Rows", align: "right", cell: (t) => t.row_count },
  { id: "uploaded", header: "Uploaded at", cell: (t) => t.uploaded_at },
];

export function TapeList() {
  const { state, setOffset } = useTapeList();
  return (
    <ListView
      state={state}
      caption="Tape submissions"
      columns={COLUMNS}
      rowKey={(t) => t.submission_id}
      emptyMessage="This bank has no tape submissions yet."
      onOffsetChange={setOffset}
    />
  );
}
