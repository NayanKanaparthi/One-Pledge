"use client";

// This bank's tape submissions, newest first as the bank orders them, each linking to its progress.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import type { Column } from "@/components/table/data-table";
import { ListView } from "@/components/table/list-view";

import { useTapeList, type Tape } from "./use-tapes";

const COLUMNS: readonly Column<Tape>[] = [
  {
    id: "file",
    header: "File",
    cell: (t) => (
      <Link
        href={`/tapes/${t.submission_id}`}
        className="font-mono text-xs whitespace-nowrap underline"
        data-testid="tape-link"
      >
        {t.file_name}
      </Link>
    ),
  },
  { id: "kind", header: "Kind", cell: (t) => <Tag value={t.kind} /> },
  {
    id: "as_of",
    header: "As of",
    cell: (t) => <span className="font-mono text-xs whitespace-nowrap">{t.as_of_date}</span>,
  },
  {
    id: "status",
    header: "Status",
    cell: (t) => <StatusPill value={t.status} testId="tape-status" />,
  },
  { id: "rows", header: "Rows", align: "right", cell: (t) => t.row_count },
  {
    id: "uploaded",
    header: "Uploaded at",
    cell: (t) => <span className="font-mono text-xs whitespace-nowrap">{t.uploaded_at}</span>,
  },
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
