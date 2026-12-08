"use client";

// The registry chain section of the bank's integrity report (SPEC 7 scene 9; SPEC_DECISIONS 6, 113),
// as the design's status banner: the chain status, where the bank says it breaks, each failure's
// reason and checkpoint, and the checkpoints the bank received and verified. Shown as the bank
// reported it; the headline only words the bank's first_bad_event_seq.
import { Fact, StatusBanner } from "@/components/status/status-banner";
import { Tag } from "@/components/status/tag";

import type { IntegrityReport } from "./use-integrity";

type Chain = IntegrityReport["registry_chain"];

function headline(chain: Chain): string {
  const first = chain.failures.find((f) => f.first_bad_event_seq !== null)?.first_bad_event_seq;
  if (chain.status === "OK") return "The ledger chain is intact";
  if (chain.status === "BROKEN" && first !== undefined)
    return `The ledger chain breaks at seq ${first}`;
  if (chain.status === "BROKEN") return "The ledger chain does not verify";
  return `Registry hash chain: ${chain.status}`;
}

export function ChainSection({ chain }: { chain: Chain }) {
  const last = chain.last_verified;
  return (
    <section aria-labelledby="chain-heading" className="flex flex-col gap-4">
      <h2 id="chain-heading" className="sr-only">
        Registry hash chain
      </h2>
      <StatusBanner
        status={chain.status}
        pillTestId="chain-status"
        headingLevel={3}
        title={headline(chain)}
      >
        {chain.failures.map((f) => (
          <span
            key={f.checkpoint_id}
            className="inline-flex flex-wrap items-center gap-x-7 gap-y-2"
          >
            <Fact label="Reason">
              <Tag value={f.failure_reason} testId="failure-reason" />
            </Fact>
            <Fact label="Checkpoint">
              <span className="font-mono" data-testid="failure-checkpoint-seq">
                {f.checkpoint_seq}
              </span>
            </Fact>
            <Fact label="First bad seq">
              <span className="font-mono font-semibold" data-testid="failure-first-bad-seq">
                {f.first_bad_event_seq ?? "none"}
              </span>
            </Fact>
          </span>
        ))}
        <span data-testid="chain-checkpoints">
          <span className="text-ink">{chain.checkpoints_received}</span> checkpoints received,{" "}
          <span className="text-ink">{chain.checkpoints_verified}</span> verified, as the bank
          reports them.
          {last
            ? ` Last verified: checkpoint ${last.checkpoint_seq}, up to ledger seq ${last.last_event_seq}.`
            : " None verified yet."}
        </span>
        {chain.failures.length === 0 ? (
          <span className="text-ink" data-testid="no-break">
            No break found.
          </span>
        ) : null}
      </StatusBanner>
    </section>
  );
}
