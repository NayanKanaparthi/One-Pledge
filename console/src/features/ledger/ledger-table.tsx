"use client";

// Ledger events as the registry returned them (SPEC 8.1; `registry.yaml` LedgerEvent): seq, type,
// time, the three hashes and the codes-only payload. The fetched list is shown 100 rows at a time
// with the shared pager (SPEC_DECISIONS 107); the console adds and computes nothing.
import { useState } from "react";

import { EmptyState } from "@/components/state/empty-state";
import { DataTable, type Column } from "@/components/table/data-table";
import { Pager } from "@/components/table/pager";
import { Tag } from "@/components/status/tag";
import { MonoValue } from "@/components/value/mono-value";
import { formatTime } from "@/lib/format";

import { payloadText } from "./ledger-search";
import type { LedgerEvent } from "./use-ledger";

export const ROWS_PER_PAGE = 100;

function Hash({ value, label, muted }: { value: string; label: string; muted?: boolean }) {
  return (
    <MonoValue value={value} label={label} truncate className={muted ? "text-ink-2" : undefined} />
  );
}

const COLUMNS: readonly Column<LedgerEvent>[] = [
  {
    id: "seq",
    header: "Seq",
    align: "right",
    cell: (e) => (
      <span className="font-mono font-semibold" data-testid="event-seq">
        {e.seq}
      </span>
    ),
  },
  { id: "type", header: "Event", cell: (e) => <Tag value={e.event_type} testId="event-type" /> },
  {
    id: "recorded",
    header: "Recorded",
    cell: (e) => (
      <span className="font-mono text-sm whitespace-nowrap text-neu">
        {formatTime(e.recorded_at)}
      </span>
    ),
  },
  {
    id: "payload-hash",
    header: "Payload hash",
    cell: (e) => <Hash value={e.payload_hash} label={`payload hash of seq ${e.seq}`} />,
  },
  {
    id: "prev-hash",
    header: "Previous hash",
    cell: (e) => <Hash value={e.prev_hash} label={`prev hash of seq ${e.seq}`} muted />,
  },
  {
    id: "event-hash",
    header: "Event hash",
    cell: (e) => <Hash value={e.event_hash} label={`event hash of seq ${e.seq}`} />,
  },
  {
    id: "payload",
    header: "Payload (codes only)",
    cell: (e) => (
      <details className="max-w-md min-w-60">
        <summary className="cursor-pointer text-sm text-ink-2">Show payload</summary>
        <pre
          tabIndex={0}
          aria-label={`Payload of event ${e.seq}`}
          className="mt-2 max-h-40 overflow-auto rounded-[10px] border border-line bg-subtle px-3.5 py-3 font-mono text-[13px] leading-relaxed"
          data-testid="event-payload"
        >
          {payloadText(e)}
        </pre>
      </details>
    ),
  },
];

export function LedgerTable({
  events,
  emptyMessage,
}: {
  events: readonly LedgerEvent[];
  emptyMessage: string;
}) {
  const [offset, setOffset] = useState(0);
  if (events.length === 0) return <EmptyState message={emptyMessage} />;
  return (
    <div>
      <DataTable
        caption="Ledger events"
        columns={COLUMNS}
        rows={events.slice(offset, offset + ROWS_PER_PAGE)}
        rowKey={(e) => e.seq}
      />
      <Pager
        limit={ROWS_PER_PAGE}
        offset={offset}
        total={events.length}
        onOffsetChange={setOffset}
      />
    </div>
  );
}
