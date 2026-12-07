"use client";

// The registry ledger around the entry the bank's verify named (SPEC 7 scene 9; SPEC_DECISIONS 24,
// 113): hash chain headers only, from this console's route. The row at `first_bad_event_seq` is
// marked; the console compares no hash itself.
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { MonoValue } from "@/components/value/mono-value";
import { cn } from "@/lib/utils";

import { useLedgerHeaders } from "./use-integrity";

const HEADERS = ["Seq", "Event type", "Recorded at", "Payload hash", "Prev hash", "Event hash"];

export function LedgerAround({ seq, marked }: { seq: number; marked: readonly number[] }) {
  const headers = useLedgerHeaders(seq);
  return (
    <section aria-labelledby="around-heading" className="mt-8">
      <h2 id="around-heading" className="mb-2 text-lg font-semibold">
        The registry ledger around seq {seq}
      </h2>
      <p className="mb-3 max-w-prose text-sm text-muted-foreground">
        Hash chain headers as the registry serves them to every member: no payload.
      </p>
      {headers.status === "loading" ? <LoadingState what="the ledger headers" /> : null}
      {headers.status === "error" ? <ErrorState error={headers.error} /> : null}
      {headers.status === "ready" ? (
        <div
          role="region"
          aria-label={`Ledger headers around seq ${seq}`}
          tabIndex={0}
          className="overflow-x-auto rounded-xl border border-border bg-surface focus-visible:outline-2 focus-visible:outline-ring"
        >
          <table
            className="op-table w-full border-collapse font-mono text-xs"
            data-testid="ledger-around"
          >
            <caption className="sr-only">Ledger headers around seq {seq}</caption>
            <thead className="bg-muted text-left">
              <tr>
                {HEADERS.map((h) => (
                  <th
                    key={h}
                    scope="col"
                    className="border-b border-border px-3 py-2 font-sans text-xs font-medium whitespace-nowrap text-muted-foreground"
                  >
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
                    className={cn(
                      "border-t border-border first:border-t-0",
                      bad && "bg-problem-bg",
                    )}
                  >
                    <td
                      className={cn(
                        "border-l-4 px-3 py-2 whitespace-nowrap tabular-nums",
                        bad ? "border-l-problem-fg" : "border-l-transparent",
                      )}
                    >
                      <span className="inline-flex items-center gap-2">
                        <span data-testid="header-seq" className="font-semibold">
                          {e.seq}
                        </span>
                        {bad ? <StatusPill value="First bad entry" tone="problem" /> : null}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <Tag value={e.event_type} />
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">{e.recorded_at}</td>
                    <td className="px-3 py-2">
                      <MonoValue
                        value={e.payload_hash}
                        label={`payload hash of seq ${e.seq}`}
                        truncate
                      />
                    </td>
                    <td className="px-3 py-2">
                      <MonoValue value={e.prev_hash} label={`prev hash of seq ${e.seq}`} truncate />
                    </td>
                    <td className="px-3 py-2">
                      <MonoValue
                        value={e.event_hash}
                        label={`event hash of seq ${e.seq}`}
                        truncate
                      />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
