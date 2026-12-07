"use client";

// The registry sync button and its result (SPEC_DECISIONS 91). Shown only where roles.ts gives the
// role REGISTRY_SYNC; the five counts are the bank's, unjudged.
import { ErrorState } from "@/components/state/error-state";

import type { SyncResult } from "./use-integrity";
import { useRegistrySync } from "./use-integrity";

const COUNTS: readonly { field: keyof SyncResult; label: string }[] = [
  { field: "messages_processed", label: "Messages processed" },
  { field: "alerts_created", label: "Alerts created" },
  { field: "case_updates_applied", label: "Case updates applied" },
  { field: "checkpoints_verified", label: "Checkpoints verified" },
  { field: "checkpoints_failed", label: "Checkpoints failed" },
];

export function SyncPanel({ onSynced }: { onSynced: () => void }) {
  const { state, result, sync } = useRegistrySync();
  return (
    <section aria-labelledby="sync-heading" className="mb-6">
      <h2 id="sync-heading" className="mb-2 text-lg font-semibold">
        Registry
      </h2>
      <button
        type="button"
        data-testid="sync-registry"
        disabled={state.status === "submitting"}
        onClick={async () => {
          if (await sync()) onSynced();
        }}
        className="rounded-md border border-border px-3 py-2 text-sm font-medium hover:bg-accent disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-ring"
      >
        {state.status === "submitting" ? "Syncing" : "Sync with the registry now"}
      </button>
      {state.status === "error" ? (
        <div className="mt-3">
          <ErrorState error={state.error} />
        </div>
      ) : null}
      {result ? (
        <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-5">
          {COUNTS.map(({ field, label }) => (
            <div key={field}>
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="font-mono text-base tabular-nums" data-testid={`sync-${field}`}>
                {result[field]}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
    </section>
  );
}
