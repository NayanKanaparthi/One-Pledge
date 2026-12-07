// The ten counts of a tape, each as the bank returned it (bank_agent.yaml TapeCounts). No sum, no
// check: whether they agree is the bank's and the registry's business (SPEC_DECISIONS 82). The lead
// counts come first and largest (DESIGN_DIRECTION 4.2); the order is fixed, not chosen by value.
import type { Tape } from "./use-tapes";

type Field = keyof Tape["counts"];

const LEAD: readonly { field: Field; label: string }[] = [
  { field: "rows", label: "Rows" },
  { field: "items_locked", label: "Locked" },
  { field: "items_conflict", label: "Conflict" },
  { field: "loans_held_local", label: "Loans held in the bank" },
];

const MINOR: readonly { field: Field; label: string }[] = [
  { field: "rows_rejected", label: "Rows rejected in cleaning" },
  { field: "rows_fixed", label: "Rows fixed in cleaning" },
  { field: "loans_accepted", label: "Loans accepted" },
  { field: "items_submitted", label: "Sent to the registry" },
  { field: "items_released", label: "Released" },
  { field: "items_rejected", label: "Rejected by the registry" },
];

function Count({
  field,
  label,
  lead,
  value,
}: {
  field: Field;
  label: string;
  lead: boolean;
  value: number;
}) {
  return (
    <div className="op-count" data-lead={lead ? "yes" : "no"}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="op-count-value mt-1 tabular-nums" data-testid={`count-${field}`}>
        {value}
      </dd>
    </div>
  );
}

export function TapeCounts({ counts }: { counts: Tape["counts"] }) {
  return (
    <div className="space-y-3">
      <dl className="op-counts">
        {LEAD.map(({ field, label }) => (
          <Count key={field} field={field} label={label} lead value={counts[field]} />
        ))}
      </dl>
      <dl className="op-counts op-counts-minor">
        {MINOR.map(({ field, label }) => (
          <Count key={field} field={field} label={label} lead={false} value={counts[field]} />
        ))}
      </dl>
    </div>
  );
}
