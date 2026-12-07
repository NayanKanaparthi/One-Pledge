"use client";

// The registry chain section of the bank's integrity report (SPEC 7 scene 9; SPEC_DECISIONS 6, 113):
// its status, the checkpoints the bank received and verified, and each failure with the first ledger
// seq where the chain does not verify. Shown as the bank reported it.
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
    cell: (f) => (
      <span className="font-mono text-xs" data-testid="failure-reason">
        {f.failure_reason}
      </span>
    ),
  },
  {
    id: "seq",
    header: "First bad event seq",
    align: "right",
    cell: (f) => <span data-testid="failure-first-bad-seq">{f.first_bad_event_seq ?? "none"}</span>,
  },
  {
    id: "received",
    header: "Received at",
    cell: (f) => <span className="font-mono text-xs">{f.received_at}</span>,
  },
];

export function ChainSection({ chain }: { chain: Chain }) {
  const last = chain.last_verified;
  return (
    <section aria-labelledby="chain-heading" className="mt-6">
      <h2 id="chain-heading" className="mb-2 text-lg font-semibold">
        Registry hash chain:{" "}
        <span className="font-mono" data-testid="chain-status">
          {chain.status}
        </span>
      </h2>
      <p className="mb-3 text-sm" data-testid="chain-checkpoints">
        {chain.checkpoints_received} checkpoints received, {chain.checkpoints_verified} verified.
        {last
          ? ` Last verified: checkpoint ${last.checkpoint_seq}, up to ledger seq ${last.last_event_seq}.`
          : " None verified yet."}
      </p>
      {chain.failures.length > 0 ? (
        <DataTable
          caption="Registry chain failures"
          columns={COLUMNS}
          rows={chain.failures}
          rowKey={(f) => f.checkpoint_id}
        />
      ) : (
        <p className="text-sm" data-testid="no-break">
          No break found.
        </p>
      )}
    </section>
  );
}
