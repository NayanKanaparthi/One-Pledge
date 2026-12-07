"use client";

// The confirm step of a release (DESIGN_DIRECTION 4.5; SPEC_DECISIONS 135): it repeats what will be
// sent, the number of loans, the facility and the as-of date, and sends nothing itself. Confirm
// reports the click to the panel, which sends the unchanged request; Cancel closes the step.
import { useEffect, useRef } from "react";

import { BUTTON, PRIMARY_BUTTON } from "@/components/ui/controls";

export interface ReleaseConfirmProps {
  count: number;
  facility: string;
  asOfDate: string;
  submitting: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ReleaseConfirm({
  count,
  facility,
  asOfDate,
  submitting,
  onConfirm,
  onCancel,
}: ReleaseConfirmProps) {
  const confirm = useRef<HTMLButtonElement>(null);
  useEffect(() => confirm.current?.focus(), []);
  return (
    <div
      role="group"
      aria-labelledby="release-confirm-text"
      className="op-tone-attention mt-4 rounded-xl border border-[var(--tone-line)] bg-[var(--tone-bg)] p-4"
      data-testid="release-confirm-step"
    >
      <p id="release-confirm-text" className="text-sm">
        Release <span className="font-semibold tabular-nums">{count}</span> loans from{" "}
        <span className="font-semibold">{facility}</span> as of{" "}
        <span className="font-mono">{asOfDate}</span>? The bank sends the release to the registry,
        and another bank can then lock these loans.
      </p>
      <div className="mt-3 flex gap-2">
        <button
          ref={confirm}
          type="button"
          className={PRIMARY_BUTTON}
          disabled={submitting}
          onClick={onConfirm}
          data-testid="release-confirm"
        >
          {submitting ? "Releasing" : "Confirm release"}
        </button>
        <button type="button" className={BUTTON} disabled={submitting} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}
