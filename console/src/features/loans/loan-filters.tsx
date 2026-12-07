"use client";

// The state and facility filters of the loans table (SPEC_DECISIONS 93). They only report the
// choice; the screen writes it to the URL as a contract state and a facility UUID.
import { ErrorState } from "@/components/state/error-state";
import { MAX_PAGE, useFacilities } from "@/features/facilities/use-facilities";

import { LOAN_STATES, type LoanFilter } from "./use-loans";

const FIELD =
  "mt-1 block rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-ring";

export function LoanFilters({
  filter,
  onChange,
}: {
  filter: LoanFilter;
  onChange: (next: LoanFilter) => void;
}) {
  const facilities = useFacilities(MAX_PAGE);
  if (facilities.state.status === "error") return <ErrorState error={facilities.state.error} />;
  const choices = facilities.state.status === "ready" ? facilities.state.page.items : [];
  return (
    <form className="mb-4 flex flex-wrap gap-4" aria-label="Filter loans">
      <label className="text-sm">
        State
        <select
          className={FIELD}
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
      <label className="text-sm">
        Facility
        <select
          className={FIELD}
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
    </form>
  );
}
