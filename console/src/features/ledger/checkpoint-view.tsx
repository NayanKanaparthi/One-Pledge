"use client";

// The registry's newest signed checkpoint (SPEC 8.1; `registry.yaml` SignedCheckpoint), as returned.
// The console does not check the signature; the banks do.
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { MonoValue } from "@/components/value/mono-value";
import { formatTime } from "@/lib/format";

import { useCheckpoint } from "./use-ledger";

export function CheckpointView() {
  const loaded = useCheckpoint();
  if (loaded.status === "loading") return <LoadingState what="the latest checkpoint" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const { body, signing_key_id } = loaded.data;
  return (
    <section
      aria-labelledby="checkpoint-heading"
      className="op-card grid items-start gap-x-7 gap-y-3 sm:grid-cols-2 lg:grid-cols-[auto_repeat(4,minmax(0,1fr))]"
      data-testid="checkpoint"
    >
      <h2 id="checkpoint-heading" className="text-xl leading-7 font-semibold lg:row-span-2 lg:pr-2">
        Latest checkpoint
      </h2>
      <Big label="Checkpoint seq" id="checkpoint-seq" value={body.checkpoint_seq} />
      <Big label="Last event seq" id="checkpoint-last-seq" value={body.last_event_seq} />
      <div className="min-w-0">
        <p className="text-[13px] text-ink-2">Head hash</p>
        <p className="mt-2 text-[15px]">
          <MonoValue
            value={body.head_hash}
            label="head hash"
            testId="checkpoint-head-hash"
            truncate
          />
        </p>
      </div>
      <div className="min-w-0">
        <p className="text-[13px] text-ink-2">Signed at</p>
        <p className="mt-2 font-mono text-[15px]">
          {formatTime(body.signed_at)}
          <span className="sr-only" data-testid="checkpoint-signed-at">
            {body.signed_at}
          </span>
        </p>
      </div>
      <p className="text-sm text-ink-2 lg:col-[2/-1]">
        Signed with{" "}
        <span className="font-mono text-ink" data-testid="checkpoint-key">
          {signing_key_id}
        </span>
      </p>
    </section>
  );
}

function Big({ label, id, value }: { label: string; id: string; value: number }) {
  return (
    <div>
      <p className="text-[13px] text-ink-2">{label}</p>
      <p className="mt-1 font-mono text-[28px] leading-9 font-semibold" data-testid={id}>
        {value}
      </p>
    </div>
  );
}
