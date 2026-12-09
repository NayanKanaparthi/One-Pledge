// The alerts on one loan, as the bank returned them: each links to the alert by its id.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";

import type { LoanLineage } from "./use-loans";

export function LoanAlerts({ alerts }: { alerts: LoanLineage["alerts"] }) {
  if (alerts.length === 0) {
    return (
      <p className="text-[15px] text-ink-2" data-testid="loan-alert-list">
        none
      </p>
    );
  }
  return (
    <ul className="flex flex-col gap-2" data-testid="loan-alert-list">
      {alerts.map((a) => (
        <li key={a.alert_id} className="flex flex-wrap items-center gap-3">
          <StatusPill value={a.status} />
          <Link href={`/alerts/${a.alert_id}`} className="op-link font-mono">
            {a.alert_id}
          </Link>
          <Tag value={a.role} />
        </li>
      ))}
    </ul>
  );
}
