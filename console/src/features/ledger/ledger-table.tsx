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

import { payloadText } from "./ledger-search";
import type { LedgerEvent } from "./use-ledger";

export const ROWS_PER_PAGE = 100;

const COLUMNS: readonly Column<LedgerEvent>[] = [
  {
    id: "seq",
    header: "Seq",
    align: "right",
    cell: (e) => (
      <span className="font-mono text-xs font-semibold" data-testid="event-seq">
        {e.seq}
      </span>
    ),
  },
  {
    id: "type",
    header: "Event type",
    cell: (e) => <Tag value={e.event_type} testId="event-type" />,
  },
  {
    id: "recorded",
    header: "Recorded at",
    cell: (e) => <span className="font-mono text-xs whitespace-nowrap">{e.recorded_at}</span>,
  },
  {
    id: "hashes",
    header: "Hashes",
    cell: (e) => (
      <dl className="grid grid-cols-[max-content_auto] items-center gap-x-2 font-mono text-xs">
        <dt className="text-muted-foreground">payload</dt>
        <dd>
          <MonoValue value={e.payload_hash} label={`payload hash of seq ${e.seq}`} truncate />
        </dd>
        <dt className="text-muted-foreground">prev</dt>
        <dd>
          <MonoValue value={e.prev_hash} label={`prev hash of seq ${e.seq}`} truncate />
        </dd>
        <dt className="text-muted-foreground">event</dt>
        <dd>
          <MonoValue value={e.event_hash} label={`event hash of seq ${e.seq}`} truncate />
        </dd>
      </dl>
    ),
  },
  {
    id: "payload",
    header: "Payload (codes only)",
    cell: (e) => (
      <pre
        tabIndex={0}
        aria-label={`Payload of event ${e.seq}`}
        className="max-h-40 max-w-md min-w-72 overflow-auto rounded-lg bg-muted p-2 text-xs"
        data-testid="event-payload"
      >
        {payloadText(e)}
      </pre>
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
