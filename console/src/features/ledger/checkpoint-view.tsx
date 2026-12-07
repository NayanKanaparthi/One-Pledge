"use client";

// The registry's newest signed checkpoint (SPEC 8.1; `registry.yaml` SignedCheckpoint), as returned.
// The console does not check the signature; the banks do.
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";

import { useCheckpoint } from "./use-ledger";

export function CheckpointView() {
  const loaded = useCheckpoint();
  if (loaded.status === "loading") return <LoadingState what="the latest checkpoint" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const { body, signing_key_id } = loaded.data;
  const rows: readonly [string, string, string | number][] = [
    ["Checkpoint", "checkpoint-seq", body.checkpoint_seq],
    ["Last event seq", "checkpoint-last-seq", body.last_event_seq],
    ["Head hash", "checkpoint-head-hash", body.head_hash],
    ["Signed at", "checkpoint-signed-at", body.signed_at],
    ["Signing key", "checkpoint-key", signing_key_id],
  ];
  return (
    <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2" data-testid="checkpoint">
      {rows.map(([label, id, value]) => (
        <div key={id}>
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="font-mono text-xs break-all" data-testid={id}>
            {value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
