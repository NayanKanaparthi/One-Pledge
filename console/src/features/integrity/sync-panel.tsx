"use client";

// The registry sync button and its result (SPEC_DECISIONS 91). Shown only where roles.ts gives the
// role REGISTRY_SYNC; the five counts are the bank's, unjudged.
import { ErrorState } from "@/components/state/error-state";
import { BUTTON } from "@/components/ui/controls";

import type { SyncResult } from "./use-integrity";
import { useRegistrySync } from "./use-integrity";

const COUNTS: readonly { field: keyof SyncResult; label: string }[] = [
  { field: "messages_processed", label: "Messages processed" },
  { field: "alerts_created", label: "Alerts created" },
  { field: "case_updates_applied", label: "Case updates applied" },
  { field: "checkpoints_verified", label: "Checkpoints verified" },
  { field: "checkpoints_failed", label: "Checkpoints failed" },
];

function SyncIcon() {
  return (
    <svg
      viewBox="0 0 16 16"
      width="15"
      height="15"
      aria-hidden="true"
      focusable="false"
      fill="none"
    >
      <path
        d="M13.5 6.5A5.5 5.5 0 0 0 3.3 4.8M2.5 9.5a5.5 5.5 0 0 0 10.2 1.7M3 2v3h3M13 14v-3h-3"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function SyncPanel({ onSynced }: { onSynced: () => void }) {
  const { state, result, sync } = useRegistrySync();
  return (
    <section aria-label="Registry sync" className="flex max-w-xl flex-col items-end gap-3">
      <button
        type="button"
        data-testid="sync-registry"
        disabled={state.status === "submitting"}
        onClick={async () => {
          if (await sync()) onSynced();
        }}
        className={BUTTON}
      >
        <SyncIcon />
        {state.status === "submitting" ? "Syncing" : "Sync the registry"}
      </button>
      {state.status === "error" ? <ErrorState error={state.error} /> : null}
      {result ? (
        <dl className="flex flex-wrap justify-end gap-x-5 gap-y-1 text-[13px] leading-[18px]">
          {COUNTS.map(({ field, label }) => (
            <div key={field} className="flex gap-1.5">
              <dt className="text-ink-2">{label}</dt>
              <dd className="font-mono tabular-nums" data-testid={`sync-${field}`}>
                {result[field]}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
    </section>
  );
}
