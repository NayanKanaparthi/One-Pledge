"use client";

// The home's side cards (design Home): the bank's alert total as GET /v1/alerts returned it, and,
// for the auditor role, the way to the Auditor screen.
import Link from "next/link";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { PRIMARY_BUTTON } from "@/components/ui/controls";
import { useAlerts } from "@/features/alerts/use-alerts";
import { cn } from "@/lib/utils";

export function HomeAlerts() {
  const { state } = useAlerts();
  return (
    <section aria-labelledby="home-alerts" className="op-card flex flex-col items-start gap-3">
      <h2 id="home-alerts" className="text-xl leading-7 font-semibold">
        Alerts
      </h2>
      {state.status === "ready" ? (
        <p className="font-mono text-[40px] leading-[44px] font-semibold" data-testid="alert-count">
          {state.page.total}
        </p>
      ) : null}
      {state.status === "loading" ? <LoadingState what="the alerts" /> : null}
      {state.status === "error" ? <ErrorState error={state.error} /> : null}
      <p className="text-ink-2">
        Alerts on this bank&apos;s own loans. The other bank is never shown.
      </p>
      <Link href="/alerts" className={cn(PRIMARY_BUTTON, "mt-2")}>
        Open alerts
      </Link>
    </section>
  );
}

export function HomeAuditor() {
  return (
    <section
      aria-labelledby="home-auditor"
      className="op-card flex max-w-xl flex-col items-start gap-3"
    >
      <h2 id="home-auditor" className="text-xl leading-7 font-semibold">
        Auditor
      </h2>
      <p className="text-ink-2">
        Ask the bank to verify its ledger copy, certificates and records from the first entry.
      </p>
      <Link href="/auditor" className={cn(PRIMARY_BUTTON, "mt-2")}>
        Open the auditor
      </Link>
    </section>
  );
}
