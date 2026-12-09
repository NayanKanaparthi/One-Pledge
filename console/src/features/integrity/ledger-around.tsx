"use client";

// The registry ledger around the entry the bank's verify named (SPEC 7 scene 9; SPEC_DECISIONS 24,
// 113), as the design's inspectable log: hash chain headers only, from this console's route. The row
// at `first_bad_event_seq` is marked with a red bar and a pill; the console compares no hash itself.
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { MonoValue } from "@/components/value/mono-value";
import { formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { useLedgerHeaders } from "./use-integrity";

const HEADERS = [
  "Seq",
  "Event type",
  "Recorded",
  "Payload hash",
  "Prev hash",
  "Event hash",
  "Mark",
];
const TD = "border-b border-line px-4 whitespace-nowrap";

export function LedgerAround({ seq, marked }: { seq: number; marked: readonly number[] }) {
  const headers = useLedgerHeaders(seq);
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-line bg-subtle px-5 py-4">
        <h2 id="around-heading" className="text-[15px] leading-6 font-semibold">
          Ledger headers around seq {seq}
        </h2>
        <p className="text-sm text-ink-2">Entries on each side, headers only: no payload.</p>
      </div>
      {headers.status === "loading" ? <LoadingState what="the ledger headers" /> : null}
      {headers.status === "error" ? <ErrorState error={headers.error} /> : null}
      {headers.status === "ready" ? (
        <div
          role="region"
          aria-label={`Ledger headers around seq ${seq}`}
          tabIndex={0}
          className="overflow-x-auto"
        >
          <table
            className="op-table w-full border-collapse font-mono text-[13px]"
            data-testid="ledger-around"
          >
            <caption className="sr-only">Ledger headers around seq {seq}</caption>
            <thead className="sr-only">
              <tr>
                {HEADERS.map((h) => (
                  <th key={h} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {headers.data.events.map((e) => {
                const bad = marked.includes(e.seq);
                return (
                  <tr
                    key={e.seq}
                    aria-current={bad ? "true" : undefined}
                    data-testid={bad ? "bad-event-row" : "header-row"}
                    className={cn("[&:last-child>td]:border-b-0", bad && "[&>td]:!bg-bad-bg")}
                  >
                    <td
                      className={cn(
                        TD,
                        "w-16 text-right",
                        bad && "font-semibold text-bad shadow-[inset_3px_0_0_var(--bad)]",
                      )}
                    >
                      <span data-testid="header-seq">{e.seq}</span>
                    </td>
                    <td className={TD}>
                      <Tag value={e.event_type} />
                    </td>
                    <td className={cn(TD, "text-ink-2")}>{formatTime(e.recorded_at)}</td>
                    <td className={TD}>
                      <MonoValue
                        value={e.payload_hash}
                        label={`payload hash of seq ${e.seq}`}
                        truncate
                        className={bad ? "text-bad" : undefined}
                      />
                    </td>
                    <td className={cn(TD, "text-ink-2")}>
                      <MonoValue value={e.prev_hash} label={`prev hash of seq ${e.seq}`} truncate />
                    </td>
                    <td className={TD}>
                      <MonoValue
                        value={e.event_hash}
                        label={`event hash of seq ${e.seq}`}
                        truncate
                      />
                    </td>
                    <td className={cn(TD, "text-right")}>
                      {bad ? <StatusPill value="First bad entry" tone="problem" onTint /> : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
