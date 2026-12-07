"use client";

// The registry ledger around the entry the bank's verify named (SPEC 7 scene 9; SPEC_DECISIONS 24,
// 113): hash chain headers only, from this console's route. The row at `first_bad_event_seq` is
// marked; the console compares no hash itself.
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { cn } from "@/lib/utils";

import { useLedgerHeaders } from "./use-integrity";

const MONO = "font-mono text-xs break-all";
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
          className="overflow-x-auto rounded-md border border-border focus-visible:outline-2 focus-visible:outline-ring"
        >
          <table className="w-full border-collapse text-sm" data-testid="ledger-around">
            <caption className="sr-only">Ledger headers around seq {seq}</caption>
            <thead className="bg-muted text-left">
              <tr>
                {HEADERS.map((h) => (
                  <th key={h} scope="col" className="px-3 py-2 font-medium text-muted-foreground">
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
                      "border-t border-border",
                      bad && "bg-destructive/10 outline outline-2 outline-destructive",
                    )}
                  >
                    <td className="px-3 py-2 text-right tabular-nums">
                      <span data-testid="header-seq">{e.seq}</span>
                      {bad ? (
                        <span className="ml-2 font-semibold text-destructive">First bad entry</span>
                      ) : null}
                    </td>
                    <td className="px-3 py-2 font-mono text-xs">{e.event_type}</td>
                    <td className={cn("px-3 py-2", MONO)}>{e.recorded_at}</td>
                    <td className={cn("px-3 py-2", MONO)}>{e.payload_hash}</td>
                    <td className={cn("px-3 py-2", MONO)}>{e.prev_hash}</td>
                    <td className={cn("px-3 py-2", MONO)}>{e.event_hash}</td>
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
