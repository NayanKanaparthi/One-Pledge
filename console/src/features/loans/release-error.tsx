// The bank's answer when a release is refused (SPEC_DECISIONS 99): the contract error, and for
// LOAN_NOT_LOCKED also the loan ids its details name (bank_agent.yaml). Shown as returned.
import { ErrorState } from "@/components/state/error-state";
import { isUuid } from "@/lib/format";

import type { ReleaseState } from "./use-loans";

export /** The bank's error; for LOAN_NOT_LOCKED also the loan ids its details name (bank_agent.yaml). */
function ReleaseError({ state }: { state: ReleaseState }) {
  if (state.status !== "error") return null;
  const ids =
    state.error?.code === "LOAN_NOT_LOCKED"
      ? (state.error.details ?? [])
          .filter((d) => d.field === "loan_ids" && isUuid(d.issue))
          .map((d) => d.issue)
      : [];
  return (
    <div className="mt-4 space-y-2" data-testid="release-error">
      <ErrorState error={state.error} />
      {ids.length > 0 ? (
        <ul className="font-mono text-xs" data-testid="not-locked-ids">
          {ids.map((id) => (
            <li key={id}>{id}</li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
