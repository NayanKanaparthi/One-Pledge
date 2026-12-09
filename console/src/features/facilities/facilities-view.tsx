"use client";

// The Facilities screen: each credit line with its loan counts by state, as the bank returned them
// (SPEC 7 scene 1). The console sums nothing.
import { PageHeader } from "@/components/layout/page-header";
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
    cell: (f) => (
      <span className="font-mono whitespace-nowrap">{formatCents(f.credit_limit_cents)}</span>
    ),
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
    cell: (f) => (
      <span className="font-mono" data-testid={`count-${state}`}>
        {f.loan_counts[state]}
      </span>
    ),
  })),
  {
    id: "locked",
    header: "Locked balance",
    align: "right",
    cell: (f) => (
      <span className="font-mono whitespace-nowrap">{formatCents(f.locked_balance_cents)}</span>
    ),
  },
];

export function FacilitiesView() {
  const { state, setOffset } = useFacilities();
  return (
    <>
      <PageHeader
        title="Facilities"
        subtitle="The credit lines this bank extends, with loan counts by state as the bank reports them."
      />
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
