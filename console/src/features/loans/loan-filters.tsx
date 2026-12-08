"use client";

// The state and facility filters of the loans table (SPEC_DECISIONS 93, 103). They only report the
// choice; the screen writes it to the URL as a contract state and a facility UUID. A failed facility
// list shows its error in place of the facility filter only; the state filter stays.
import { ErrorState } from "@/components/state/error-state";
import { FIELD } from "@/components/ui/controls";
import { MAX_PAGE, useFacilities } from "@/features/facilities/use-facilities";

import { LOAN_STATES, type LoanFilter } from "./use-loans";
import { cn } from "@/lib/utils";

const LABEL = "flex items-center gap-2 text-sm text-ink-2";

export function LoanFilters({
  filter,
  onChange,
}: {
  filter: LoanFilter;
  onChange: (next: LoanFilter) => void;
}) {
  const facilities = useFacilities(MAX_PAGE);
  const choices = facilities.state.status === "ready" ? facilities.state.page.items : [];
  return (
    <form className="flex flex-wrap items-center gap-4" aria-label="Filter loans">
      <label className={LABEL}>
        State
        <select
          className={cn(FIELD, "w-36")}
          data-testid="filter-state"
          value={filter.state ?? ""}
          onChange={(e) =>
            onChange({ ...filter, state: LOAN_STATES.find((s) => s === e.target.value) })
          }
        >
          <option value="">All states</option>
          {LOAN_STATES.map((state) => (
            <option key={state} value={state}>
              {state}
            </option>
          ))}
        </select>
      </label>
      {facilities.state.status === "error" ? (
        <div className="flex items-center gap-2 text-sm" data-testid="facility-filter-error">
          <p>Facility</p>
          <ErrorState error={facilities.state.error} />
        </div>
      ) : (
        <label className={LABEL}>
          Facility
          <select
            className={cn(FIELD, "w-72 max-w-full")}
            data-testid="filter-facility"
            value={filter.facilityId ?? ""}
            onChange={(e) => onChange({ ...filter, facilityId: e.target.value || undefined })}
          >
            <option value="">All facilities</option>
            {choices.map((f) => (
              <option key={f.facility_id} value={f.facility_id}>
                {f.name}
              </option>
            ))}
          </select>
        </label>
      )}
    </form>
  );
}
