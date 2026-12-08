"use client";

// The confirm step of a release, as the design's inline ConfirmPanel (SPEC_DECISIONS 135, 146): it
// repeats what will be sent, the number of loans, the facility and the as-of date, and sends
// nothing itself. Focus moves to Confirm release; Escape or Cancel closes it. Confirm reports the
// click to the panel, which sends the unchanged request.
import { useEffect, useRef, type KeyboardEvent } from "react";

import { BUTTON, DANGER_BUTTON } from "@/components/ui/controls";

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
  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape" && !submitting) {
      event.preventDefault();
      onCancel();
    }
  }
  return (
    <div
      role="group"
      aria-labelledby="release-confirm-text"
      onKeyDown={onKeyDown}
      className="op-slide mt-5 flex flex-wrap items-center gap-4 rounded-xl border border-line bg-surface px-6 py-5 shadow-pop"
      data-testid="release-confirm-step"
    >
      <div className="flex min-w-[18rem] flex-1 flex-col gap-3">
        <p id="release-confirm-text" className="text-[15px]">
          Release <span className="font-semibold tabular-nums">{count}</span> loans from{" "}
          <span className="font-semibold">{facility}</span> as of{" "}
          <span className="font-mono">{asOfDate}</span>? The bank sends the release to the registry,
          and another bank can then lock these loans.
        </p>
        <dl className="flex flex-wrap gap-x-7 gap-y-2" aria-hidden="true">
          <div>
            <dt className="text-[13px] leading-[18px] text-ink-2">Loans</dt>
            <dd className="mt-0.5 text-xl leading-7 font-semibold">{count}</dd>
          </div>
          <div>
            <dt className="text-[13px] leading-[18px] text-ink-2">Facility</dt>
            <dd className="mt-1.5 font-mono text-sm">{facility}</dd>
          </div>
          <div>
            <dt className="text-[13px] leading-[18px] text-ink-2">As of</dt>
            <dd className="mt-1.5 font-mono text-sm">{asOfDate}</dd>
          </div>
        </dl>
      </div>
      <button type="button" className={BUTTON} disabled={submitting} onClick={onCancel}>
        Cancel
      </button>
      <button
        ref={confirm}
        type="button"
        className={DANGER_BUTTON}
        disabled={submitting}
        onClick={onConfirm}
        data-testid="release-confirm"
      >
        {submitting ? "Releasing" : "Confirm release"}
      </button>
    </div>
  );
}
