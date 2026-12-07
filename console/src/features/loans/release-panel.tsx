"use client";

// Release by loan id for a credit officer (SPEC 7 scene 7; SPEC_DECISIONS 4, 22, 97, 99): the
// selected loans, a facility and an as-of date, then one POST /v1/releases. Whether the loans may
// be released is the bank's answer; the progress page of the new RELEASE submission follows.
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { ErrorState } from "@/components/state/error-state";
import { MAX_PAGE, useFacilities } from "@/features/facilities/use-facilities";
import { isUuid } from "@/lib/format";

import { SelectedLoans } from "./selected-loans";
import { useRelease, type Loan, type ReleaseState } from "./use-loans";

const FIELD =
  "mt-1 block rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-ring";
const BUTTON = "rounded-md border border-border px-3 py-2 text-sm";

/** The bank's error; for LOAN_NOT_LOCKED also the loan ids its details name (bank_agent.yaml). */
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
  const choices = facilities.state.status === "ready" ? facilities.state.page.items : [];
  const ready = facilityId !== "" && asOfDate !== "" && selected.length > 0;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    const loanIds = selected.map((l) => l.loan_id);
    const id = await release({ facility_id: facilityId, loan_ids: loanIds, as_of_date: asOfDate });
    if (id) router.push(`/tapes/${id}`);
  }

  return (
    <section aria-labelledby="release-heading" className="mb-6 rounded-md border border-border p-4">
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
            onChange={(e) => setFacilityId(e.target.value)}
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
            onChange={(e) => setAsOfDate(e.target.value)}
          />
        </label>
        <button
          type="submit"
          className={`${BUTTON} bg-primary font-medium text-primary-foreground disabled:opacity-50`}
          disabled={!ready || state.status === "submitting"}
          data-testid="release-submit"
        >
          {state.status === "submitting" ? "Releasing" : "Release"}
        </button>
      </form>
      <ReleaseError state={state} />
    </section>
  );
}
