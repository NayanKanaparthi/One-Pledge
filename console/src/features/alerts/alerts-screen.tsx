"use client";

// The Alerts screen (SPEC 7 scene 3; SPEC_DECISIONS 89, 91): this bank's alerts on its own loans,
// and for an officer the registry sync. The list is the bank's; nothing here names another bank.
import { useState } from "react";

import { ListView } from "@/components/table/list-view";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";
import { SyncPanel } from "@/features/integrity/sync-panel";

import { ALERT_COLUMNS } from "./alert-columns";
import { useAlerts } from "./use-alerts";

export function AlertsScreen() {
  const { role } = useBankSession();
  const [round, setRound] = useState(0);
  const { state, setOffset } = useAlerts(round);
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Alerts</h1>
      <p className="mt-2 mb-4 max-w-prose text-muted-foreground">
        Alerts the registry raised on this bank&apos;s own loans.
      </p>
      {canDo(role, "REGISTRY_SYNC") ? <SyncPanel onSynced={() => setRound((r) => r + 1)} /> : null}
      <ListView
        state={state}
        caption="Alerts"
        columns={ALERT_COLUMNS}
        rowKey={(a) => a.alert_id}
        emptyMessage="This bank has no alerts."
        onOffsetChange={setOffset}
      />
    </>
  );
}
