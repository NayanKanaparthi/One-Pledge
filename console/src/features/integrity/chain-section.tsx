"use client";

// The registry chain section of the bank's integrity report (SPEC 7 scene 9; SPEC_DECISIONS 6, 113):
// its status, the checkpoints the bank received and verified, and each failure with the first ledger
// seq where the chain does not verify. Shown as the bank reported it.
import { StatusBanner } from "@/components/status/status-banner";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { DataTable, type Column } from "@/components/table/data-table";

import type { IntegrityReport } from "./use-integrity";

type Chain = IntegrityReport["registry_chain"];
type Failure = Chain["failures"][number];

const COLUMNS: readonly Column<Failure>[] = [
  {
    id: "checkpoint",
    header: "Checkpoint seq",
    align: "right",
    cell: (f) => <span data-testid="failure-checkpoint-seq">{f.checkpoint_seq}</span>,
  },
  {
    id: "reason",
    header: "Failure reason",
    cell: (f) => <Tag value={f.failure_reason} testId="failure-reason" />,
  },
  {
    id: "seq",
    header: "First bad event seq",
    align: "right",
    cell: (f) => (
      <span className="font-mono font-semibold" data-testid="failure-first-bad-seq">
        {f.first_bad_event_seq ?? "none"}
      </span>
    ),
  },
  {
    id: "received",
    header: "Received at",
    cell: (f) => <span className="font-mono text-xs">{f.received_at}</span>,
  },
];

export function ChainSection({ chain }: { chain: Chain }) {
  const last = chain.last_verified;
  const reasons = [...new Set(chain.failures.map((f) => f.failure_reason))];
  return (
    <section aria-labelledby="chain-heading" className="mt-6 space-y-4">
      <StatusBanner
        status={chain.status}
        title={
          <span id="chain-heading" className="flex flex-wrap items-center gap-2">
            Registry hash chain
            <StatusPill value={chain.status} size="lg" testId="chain-status" />
          </span>
        }
      >
        <p data-testid="chain-checkpoints">
          {chain.checkpoints_received} checkpoints received, {chain.checkpoints_verified} verified.
          {last
            ? ` Last verified: checkpoint ${last.checkpoint_seq}, up to ledger seq ${last.last_event_seq}.`
            : " None verified yet."}
        </p>
        {reasons.length > 0 ? (
          <p className="mt-1 flex flex-wrap items-center gap-2">
            Reason reported by the bank:
            {reasons.map((r) => (
              <Tag key={r} value={r} />
            ))}
          </p>
        ) : null}
      </StatusBanner>
      {chain.failures.length > 0 ? (
        <DataTable
          caption="Registry chain failures"
          columns={COLUMNS}
          rows={chain.failures}
          rowKey={(f) => f.checkpoint_id}
        />
      ) : (
        <p className="text-sm text-muted-foreground" data-testid="no-break">
          No break found.
        </p>
      )}
    </section>
  );
}
