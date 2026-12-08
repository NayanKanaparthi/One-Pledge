// The ten counts of a tape, each as the bank returned it (bank_agent.yaml TapeCounts). No sum, no
// check: whether they agree is the bank's and the registry's business (SPEC_DECISIONS 82). The lead
// counts come first and largest; the order is fixed, not chosen by value. Given the submission id,
// each lead count links to that tape's loans, filtered by the state it counts (SPEC_DECISIONS 152).
import { CountGrid, type CountItem } from "@/components/status/count-grid";
import type { LoanState } from "@/features/loans/use-loans";

import type { Tape } from "./use-tapes";

type Field = keyof Tape["counts"];

const LEAD: readonly { field: Field; label: string; state?: LoanState }[] = [
  { field: "rows", label: "Rows" },
  { field: "items_locked", label: "Locked", state: "LOCKED" },
  { field: "items_conflict", label: "Conflict", state: "CONFLICT" },
  { field: "loans_held_local", label: "Held in the bank", state: "HELD_LOCAL" },
];

const MINOR: readonly { field: Field; label: string }[] = [
  { field: "rows_rejected", label: "Rejected in cleaning" },
  { field: "rows_fixed", label: "Fixed in cleaning" },
  { field: "loans_accepted", label: "Accepted" },
  { field: "items_submitted", label: "Sent to the registry" },
  { field: "items_released", label: "Released" },
  { field: "items_rejected", label: "Rejected by the registry" },
];

/** The loans of one tape, in one state or all of them. Only the UUID and the enum go in the URL. */
function loansOf(submissionId: string, state?: LoanState): string {
  return state
    ? `/loans?submission=${submissionId}&state=${state}`
    : `/loans?submission=${submissionId}`;
}

export function TapeCounts({
  counts,
  submissionId,
  animate = false,
}: {
  counts: Tape["counts"];
  /** When given, each lead count links to that tape's loans. */
  submissionId?: string;
  /** Counts up once, when the tape completes on screen. */
  animate?: boolean;
}) {
  const lead: CountItem[] = LEAD.map(({ field, label, state }) => ({
    key: field,
    label,
    value: counts[field],
    testId: `count-${field}`,
    href: submissionId ? loansOf(submissionId, state) : undefined,
    linkTestId: submissionId ? `count-link-${field}` : undefined,
  }));
  const minor: CountItem[] = MINOR.map(({ field, label }) => ({
    key: field,
    label,
    value: counts[field],
    testId: `count-${field}`,
  }));
  return (
    <div className="flex flex-col gap-4">
      <CountGrid items={lead} lead animate={animate} />
      <CountGrid items={minor} animate={animate} />
    </div>
  );
}
