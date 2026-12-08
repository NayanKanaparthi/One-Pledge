"use client";

// The Alerts screen (SPEC 7 scene 3; SPEC_DECISIONS 89, 91): this bank's alerts on its own loans,
// newest first as the bank orders them, and for an officer the registry sync. Rows that arrive
// with a sync carry a warm highlight once. Nothing here names another bank.
import { useState } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { ListView } from "@/components/table/list-view";
import { useFreshRows } from "@/components/table/use-fresh-rows";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";
import { SyncPanel } from "@/features/integrity/sync-panel";

import { ALERT_COLUMNS } from "./alert-columns";
import { useAlerts } from "./use-alerts";

export function AlertsScreen() {
  const { role } = useBankSession();
  const [round, setRound] = useState(0);
  const { state, setOffset } = useAlerts(round);
  const isFresh = useFreshRows(
    state.status === "ready" ? state.page.items.map((a) => a.alert_id) : undefined,
    round,
  );
  return (
    <>
      <PageHeader
        title="Alerts"
        meta="Matches on this bank's own loans, newest first. The other bank is never named."
        action={
          canDo(role, "REGISTRY_SYNC") ? (
            <SyncPanel onSynced={() => setRound((r) => r + 1)} />
          ) : undefined
        }
      />
      <ListView
        state={state}
        caption="Alerts"
        columns={ALERT_COLUMNS}
        rowKey={(a) => a.alert_id}
        rowLook={(a) => ({ fresh: isFresh(a.alert_id) })}
        emptyMessage="This bank has no alerts."
        onOffsetChange={setOffset}
      />
    </>
  );
}
