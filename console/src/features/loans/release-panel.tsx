"use client";

// Release by loan id for a credit officer (SPEC 7 scene 7; SPEC_DECISIONS 4, 22, 97, 99, 135): the
// selected loans, a facility and an as-of date, a confirm step, then one POST /v1/releases. Whether the loans may
// be released is the bank's answer; the progress page of the new RELEASE submission follows.
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";

import { showToast } from "@/components/feedback/toast";
import { ErrorState } from "@/components/state/error-state";
import { FIELD, LABEL, PRIMARY_BUTTON } from "@/components/ui/controls";
import { MAX_PAGE, useFacilities } from "@/features/facilities/use-facilities";

import { ReleaseConfirm } from "./release-confirm";
import { SelectedLoans } from "./selected-loans";
import { ReleaseError } from "./release-error";
import { useRelease, type Loan } from "./use-loans";
import { cn } from "@/lib/utils";

const SELECT = cn(FIELD, "mt-2 w-auto min-w-56");

export interface ReleasePanelProps {
  selected: readonly Loan[];
  onRemove: (loanId: string) => void;
  onClear: () => void;
}

export function ReleasePanel({ selected, onRemove, onClear }: ReleasePanelProps) {
  const router = useRouter();
  const facilities = useFacilities(MAX_PAGE);
  const { state, release } = useRelease();
  const [facilityId, setFacilityId] = useState("");
  const [asOfDate, setAsOfDate] = useState("");
  const [confirming, setConfirming] = useState(false);
  const releaseButton = useRef<HTMLButtonElement>(null);
  const choices = facilities.state.status === "ready" ? facilities.state.page.items : [];
  const ready = facilityId !== "" && asOfDate !== "" && selected.length > 0;

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (ready) setConfirming(true);
  }

  async function onConfirm() {
    if (!ready) return;
    const loanIds = selected.map((l) => l.loan_id);
    const id = await release({ facility_id: facilityId, loan_ids: loanIds, as_of_date: asOfDate });
    if (id) {
      showToast("Release submitted");
      router.push(`/tapes/${id}`);
    } else setConfirming(false);
  }

  const chosen = choices.find((f) => f.facility_id === facilityId);

  return (
    <section aria-labelledby="release-heading" className="op-card mt-6">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-3">
        <div className="flex flex-wrap items-baseline gap-4">
          <h2 id="release-heading" className="text-xl leading-7 font-semibold">
            Release loans
          </h2>
          <p className="text-[15px] text-ink-2" data-testid="selected-count">
            {selected.length} loans selected.{" "}
            {selected.length > 0 ? (
              <button type="button" className="op-link font-semibold" onClick={onClear}>
                Clear selection
              </button>
            ) : null}
          </p>
        </div>
        <p className="text-sm text-ink-2">Credit officer only</p>
      </div>
      <SelectedLoans loans={selected} onRemove={onRemove} />
      {facilities.state.status === "error" ? <ErrorState error={facilities.state.error} /> : null}
      <form
        onSubmit={onSubmit}
        className="mt-4 flex flex-wrap items-end gap-4"
        aria-label="Release the selected loans"
      >
        <label className={LABEL}>
          Facility
          <select
            required
            className={SELECT}
            data-testid="release-facility"
            value={facilityId}
            onChange={(e) => {
              setFacilityId(e.target.value);
              setConfirming(false);
            }}
          >
            <option value="" disabled>
              Choose a facility
            </option>
            {choices.map((f) => (
              <option key={f.facility_id} value={f.facility_id}>
                {f.code}, {f.name}
              </option>
            ))}
          </select>
        </label>
        <label className={LABEL}>
          As-of date
          <input
            type="date"
            required
            className={SELECT}
            data-testid="release-date"
            value={asOfDate}
            onChange={(e) => {
              setAsOfDate(e.target.value);
              setConfirming(false);
            }}
          />
        </label>
        <button
          ref={releaseButton}
          type="submit"
          className={PRIMARY_BUTTON}
          disabled={!ready || confirming || state.status === "submitting"}
          data-testid="release-submit"
        >
          Release selected loans
        </button>
      </form>
      {confirming && ready ? (
        <ReleaseConfirm
          count={selected.length}
          facility={chosen ? `${chosen.code}, ${chosen.name}` : facilityId}
          asOfDate={asOfDate}
          submitting={state.status === "submitting"}
          onConfirm={() => void onConfirm()}
          onCancel={() => {
            setConfirming(false);
            setTimeout(() => releaseButton.current?.focus(), 0);
          }}
        />
      ) : null}
      <ReleaseError state={state} />
    </section>
  );
}
