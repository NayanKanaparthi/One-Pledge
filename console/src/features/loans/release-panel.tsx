"use client";

// Release by loan id for a credit officer (SPEC 7 scene 7; SPEC_DECISIONS 4, 22, 97, 99, 135): the
// selected loans, a facility and an as-of date, a confirm step, then one POST /v1/releases. Whether the loans may
// be released is the bank's answer; the progress page of the new RELEASE submission follows.
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { ErrorState } from "@/components/state/error-state";
import { MAX_PAGE, useFacilities } from "@/features/facilities/use-facilities";
import { PRIMARY_BUTTON } from "@/components/ui/controls";

import { ReleaseConfirm } from "./release-confirm";
import { SelectedLoans } from "./selected-loans";
import { ReleaseError } from "./release-error";
import { useRelease, type Loan } from "./use-loans";

const FIELD =
  "mt-1 block rounded-lg border border-input bg-surface px-3 py-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-ring";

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
    if (id) router.push(`/tapes/${id}`);
    else setConfirming(false);
  }

  const chosen = choices.find((f) => f.facility_id === facilityId);

  return (
    <section aria-labelledby="release-heading" className="op-card mb-6">
      <h2 id="release-heading" className="mb-2 text-lg font-semibold">
        Release loans
      </h2>
      <p className="mb-3 text-sm" data-testid="selected-count">
        {selected.length} loans selected.{" "}
        {selected.length > 0 ? (
          <button type="button" className="underline" onClick={onClear}>
            Clear selection
          </button>
        ) : null}
      </p>
      <SelectedLoans loans={selected} onRemove={onRemove} />
      {facilities.state.status === "error" ? <ErrorState error={facilities.state.error} /> : null}
      <form
        onSubmit={onSubmit}
        className="mt-4 flex flex-wrap items-end gap-4"
        aria-label="Release the selected loans"
      >
        <label className="text-sm font-medium">
          Facility
          <select
            required
            className={FIELD}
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
        <label className="text-sm font-medium">
          As-of date
          <input
            type="date"
            required
            className={FIELD}
            data-testid="release-date"
            value={asOfDate}
            onChange={(e) => {
              setAsOfDate(e.target.value);
              setConfirming(false);
            }}
          />
        </label>
        <button
          type="submit"
          className={PRIMARY_BUTTON}
          disabled={!ready || confirming || state.status === "submitting"}
          data-testid="release-submit"
        >
          Release
        </button>
      </form>
      {confirming && ready ? (
        <ReleaseConfirm
          count={selected.length}
          facility={chosen ? `${chosen.code}, ${chosen.name}` : facilityId}
          asOfDate={asOfDate}
          submitting={state.status === "submitting"}
          onConfirm={() => void onConfirm()}
          onCancel={() => setConfirming(false)}
        />
      ) : null}
      <ReleaseError state={state} />
    </section>
  );
}
