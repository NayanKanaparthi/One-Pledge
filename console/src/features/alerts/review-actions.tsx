"use client";

// The review actions of one alert (SPEC_DECISIONS 90). roles.ts says which role may use which action;
// the returned `status` and `bank_position` say which one is on offer, as the bank states the
// transitions. The bank decides every action again and its answer is shown as it is.
import { useState, type FormEvent } from "react";

import { showToast } from "@/components/feedback/toast";
import { ErrorState } from "@/components/state/error-state";
import { FIELD, LABEL, PRIMARY_BUTTON, TEXTAREA } from "@/components/ui/controls";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";

import { useAlertReview, type Alert, type AlertReviewRequest } from "./use-alerts";
import { cn } from "@/lib/utils";
const POSITIONS = ["DATA_ERROR", "CONFIRMED_DOUBLE_PLEDGE"] as const;
export const NOTE_MAX = 500;

export function ReviewActions({
  alert,
  onChange,
}: {
  alert: Alert;
  onChange: (alert: Alert) => void;
}) {
  const { role } = useBankSession();
  const { state, review } = useAlertReview(alert.alert_id);
  const [position, setPosition] = useState("");
  const [note, setNote] = useState("");
  const start = canDo(role, "START_REVIEW") && alert.status === "NEW";
  const submit =
    canDo(role, "SUBMIT_POSITION") && alert.status === "REVIEWING" && alert.bank_position === null;

  async function send(body: AlertReviewRequest) {
    const next = await review(body);
    if (next && body.action === "SUBMIT_POSITION") showToast("Position submitted");
    if (next) onChange(next);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void send({
      action: "SUBMIT_POSITION",
      position: position as (typeof POSITIONS)[number],
      ...(note ? { note } : {}),
    });
  }

  if (!start && !submit) return null;
  return (
    <section aria-labelledby="review-heading" className="op-card p-7">
      <h2 id="review-heading" className="mb-3 text-xl leading-7 font-semibold">
        Review
      </h2>
      <p className="mb-5 text-[15px] text-ink-2">
        {start
          ? "Start a review, check the loan with the lender, then record the bank's position."
          : "Record the bank's position. The registry receives the position, never the note."}
      </p>
      {start ? (
        <button
          type="button"
          className={PRIMARY_BUTTON}
          data-testid="start-review"
          disabled={state.status === "submitting"}
          onClick={() => void send({ action: "START_REVIEW" })}
        >
          Start review
        </button>
      ) : null}
      {submit ? (
        <form
          onSubmit={onSubmit}
          aria-label="Record the bank's position"
          className="flex max-w-xl flex-col gap-5"
          data-testid="position-form"
        >
          <label className={LABEL}>
            Position
            <select
              required
              value={position}
              onChange={(e) => setPosition(e.currentTarget.value)}
              className={cn(FIELD, "mt-2")}
              data-testid="position-select"
            >
              <option value="" disabled>
                Choose a position
              </option>
              {POSITIONS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
          <label className={LABEL}>
            Note (stays inside the bank)
            <textarea
              value={note}
              maxLength={NOTE_MAX}
              onChange={(e) => setNote(e.currentTarget.value)}
              className={cn(TEXTAREA, "mt-2")}
              rows={3}
              data-testid="position-note"
            />
          </label>
          <button
            type="submit"
            className={cn(PRIMARY_BUTTON, "self-start")}
            data-testid="submit-position"
            disabled={state.status === "submitting"}
          >
            Send position to the registry
          </button>
        </form>
      ) : null}
      {state.status === "error" ? (
        <div className="mt-3" data-testid="review-error">
          <ErrorState error={state.error} />
        </div>
      ) : null}
    </section>
  );
}
