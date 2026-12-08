// The tape's outcome by loan state (SPEC 7 scenes 7 and 8; SPEC_DECISIONS 101). Each count is the
// bank's TapeCounts field, unchanged; each link opens the loans that appeared on this tape in that
// state, with their VINs, so two windows can be read side by side.
import Link from "next/link";

import type { LoanState } from "@/features/loans/use-loans";

import type { Tape } from "./use-tapes";

const OUTCOMES: readonly { state: LoanState; label: string; field: keyof Tape["counts"] }[] = [
  { state: "LOCKED", label: "Locked", field: "items_locked" },
  { state: "CONFLICT", label: "Conflict", field: "items_conflict" },
  { state: "HELD_LOCAL", label: "Held in the bank", field: "loans_held_local" },
  { state: "RELEASED", label: "Released", field: "items_released" },
];

export function OutcomeSummary({
  submissionId,
  counts,
}: {
  submissionId: string;
  counts: Tape["counts"];
}) {
  return (
    <>
      <ul className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-4">
        {OUTCOMES.map(({ state, label, field }) => (
          <li key={state}>
            <span className="block text-[13px] leading-[18px] text-ink-2">{label}</span>
            <span
              className="block text-[22px] leading-7 tabular-nums"
              data-testid={`outcome-${state}`}
            >
              {counts[field]}
            </span>
            <Link
              href={`/loans?submission=${submissionId}&state=${state}`}
              className="op-link text-[13px] font-semibold"
              data-testid={`outcome-link-${state}`}
            >
              Show the loans
            </Link>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-[13px] leading-[18px] text-ink-2">
        The counts are this tape&apos;s, as the bank recorded them. A list shows the loans of this
        tape whose state is that state now.
      </p>
    </>
  );
}
