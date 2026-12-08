"use client";

// The home's facility cards (design Home): each credit line as the bank returned it, with its loan
// counts by state, each count linking to the Loans screen filtered by that facility and state.
import Link from "next/link";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { useFacilities, type Facility } from "@/features/facilities/use-facilities";
import { formatBps, formatCents } from "@/lib/format";

const STATES = ["LOCKED", "HELD_LOCAL", "CONFLICT", "RELEASED", "PENDING"] as const;

function FacilityCard({ facility }: { facility: Facility }) {
  const facilityId = facility.facility_id;
  return (
    <article className="op-card flex flex-col gap-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col items-start gap-2">
          <Tag value={facility.code} />
          <h3 className="text-lg leading-6 font-semibold">{facility.name}</h3>
        </div>
        <StatusPill value={facility.status} />
      </div>
      <dl className="grid grid-cols-3 gap-4 border-b border-line pb-5">
        <Money label="Locked balance" value={formatCents(facility.locked_balance_cents)} strong />
        <Money label="Credit limit" value={formatCents(facility.credit_limit_cents)} />
        <Money label="Advance rate" value={formatBps(facility.advance_rate_bps)} />
      </dl>
      <ul className="grid grid-cols-3 gap-x-4 gap-y-5">
        {STATES.map((state) => (
          <li key={state}>
            <Link
              href={`/loans?facility=${facilityId}&state=${state}`}
              className="group inline-flex flex-col items-start gap-2 rounded-lg"
            >
              <span className="font-mono text-[40px] leading-[44px] font-semibold group-hover:text-accent">
                {facility.loan_counts[state]}
              </span>{" "}
              <StatusPill value={state} /> <span className="sr-only">loans in {facility.code}</span>
            </Link>
          </li>
        ))}
      </ul>
    </article>
  );
}

function Money({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-ink-2">{label}</dt>
      <dd className={`mt-1 font-mono text-lg ${strong ? "font-semibold" : ""}`}>{value}</dd>
    </div>
  );
}

export function HomeFacilities() {
  const { state } = useFacilities();
  return (
    <section aria-labelledby="home-facilities">
      <div className="mb-4 flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h2 id="home-facilities" className="text-xl leading-7 font-semibold">
          Facilities
        </h2>
        <p className="text-sm text-ink-2">Loans by state, as the bank reports them</p>
      </div>
      {state.status === "loading" ? <LoadingState what="the facilities" /> : null}
      {state.status === "error" ? <ErrorState error={state.error} /> : null}
      {state.status === "ready" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {state.page.items.map((f) => (
            <FacilityCard key={f.facility_id} facility={f} />
          ))}
        </div>
      ) : null}
    </section>
  );
}
