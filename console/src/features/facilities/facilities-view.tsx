"use client";

// The Facilities screen: each credit line with its loan counts by state, as the bank returned them
// (SPEC 7 scene 1). The console sums nothing.
import type { Column } from "@/components/table/data-table";
import { ListView } from "@/components/table/list-view";
import { formatBps, formatCents } from "@/lib/format";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";

import { useFacilities, type Facility } from "./use-facilities";

const STATES = ["PENDING", "HELD_LOCAL", "LOCKED", "CONFLICT", "RELEASED"] as const;

const COLUMNS: readonly Column<Facility>[] = [
  { id: "code", header: "Code", cell: (f) => <Tag value={f.code} /> },
  { id: "name", header: "Name", cell: (f) => f.name },
  { id: "lender", header: "Lender", cell: (f) => f.lender.legal_name },
  { id: "status", header: "Status", cell: (f) => <StatusPill value={f.status} /> },
  {
    id: "limit",
    header: "Credit limit",
    align: "right",
    cell: (f) => <span className="whitespace-nowrap">{formatCents(f.credit_limit_cents)}</span>,
  },
  {
    id: "advance",
    header: "Advance rate",
    align: "right",
    cell: (f) => formatBps(f.advance_rate_bps),
  },
  ...STATES.map((state): Column<Facility> => ({
    id: state,
    header: state,
    align: "right",
    cell: (f) => <span data-testid={`count-${state}`}>{f.loan_counts[state]}</span>,
  })),
  {
    id: "locked",
    header: "Locked balance",
    align: "right",
    cell: (f) => <span className="whitespace-nowrap">{formatCents(f.locked_balance_cents)}</span>,
  },
];

export function FacilitiesView() {
  const { state, setOffset } = useFacilities();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Facilities</h1>
      <p className="mt-2 mb-4 max-w-prose text-muted-foreground">
        The credit lines this bank extends, with loan counts by state as the bank reports them.
      </p>
      <ListView
        state={state}
        caption="Facilities"
        columns={COLUMNS}
        rowKey={(f) => f.facility_id}
        emptyMessage="This bank has no facilities."
        onOffsetChange={setOffset}
      />
    </>
  );
}
