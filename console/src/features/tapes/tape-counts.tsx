// The ten counts of a tape, each as the bank returned it (bank_agent.yaml TapeCounts). No sum, no
// check: whether they agree is the bank's and the registry's business (SPEC_DECISIONS 82).
import type { Tape } from "./use-tapes";

const COUNTS: readonly { field: keyof Tape["counts"]; label: string }[] = [
  { field: "rows", label: "Rows" },
  { field: "rows_rejected", label: "Rows rejected in cleaning" },
  { field: "rows_fixed", label: "Rows fixed in cleaning" },
  { field: "loans_accepted", label: "Loans accepted" },
  { field: "loans_held_local", label: "Loans held in the bank" },
  { field: "items_submitted", label: "Sent to the registry" },
  { field: "items_locked", label: "Locked" },
  { field: "items_conflict", label: "Conflict" },
  { field: "items_released", label: "Released" },
  { field: "items_rejected", label: "Rejected by the registry" },
];

export function TapeCounts({ counts }: { counts: Tape["counts"] }) {
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-5">
      {COUNTS.map(({ field, label }) => (
        <div key={field}>
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="font-mono text-base tabular-nums" data-testid={`count-${field}`}>
            {counts[field]}
          </dd>
        </div>
      ))}
    </dl>
  );
}
