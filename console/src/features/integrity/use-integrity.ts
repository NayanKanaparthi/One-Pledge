"use client";

// The integrity feature's data hooks (SPEC 7 scene 9; SPEC_DECISIONS 6, 9, 24, 91, 113): on the
// tab's bank, POST /v1/registry/sync, GET /v1/integrity and POST /v1/integrity/verify; and the
// ledger headers around a seq from this console's own route. The bank computes every result.
import { useState } from "react";

import { useBankSession } from "@/features/auth/session-provider";
import type { ActionState } from "@/features/tapes/use-tapes";
import type { components } from "@/generated/bank_agent";
import { ledgerHeaders, type LedgerHeaderPage } from "@/lib/api/headers-client";
import { useLoaded, type Loaded } from "@/lib/use-loaded";

export type SyncResult = components["schemas"]["SyncResult"];
export type IntegrityReport = components["schemas"]["IntegrityReport"];
export type { LedgerHeader, LedgerHeaderPage } from "@/lib/api/headers-client";

export function useRegistrySync() {
  const { client } = useBankSession();
  const [state, setState] = useState<ActionState>({ status: "idle" });
  const [result, setResult] = useState<SyncResult>();

  /** Resolves true when the bank answered 200, so the caller can reload what the sync changed. */
  async function sync(): Promise<boolean> {
    setState({ status: "submitting" });
    try {
      const { data, error } = await client.POST("/v1/registry/sync");
      if (data) {
        setResult(data);
        setState({ status: "idle" });
        return true;
      }
      setResult(undefined);
      setState({ status: "error", error: error?.error });
    } catch {
      setResult(undefined);
      setState({ status: "error" });
    }
    return false;
  }

  return { state, result, sync };
}

/** The report the bank stored last, as GET /v1/integrity returns it. */
export function useIntegrityReport(): Loaded<IntegrityReport> {
  const { client } = useBankSession();
  return useLoaded<IntegrityReport>(() => client.GET("/v1/integrity"), "integrity");
}

/** POST /v1/integrity/verify: the bank re-verifies everything from seq 1 and answers the report. */
export function useVerify() {
  const { client } = useBankSession();
  const [state, setState] = useState<ActionState>({ status: "idle" });
  const [report, setReport] = useState<IntegrityReport>();

  async function verify(): Promise<void> {
    setState({ status: "submitting" });
    try {
      const { data, error } = await client.POST("/v1/integrity/verify");
      if (data) {
        setReport(data);
        setState({ status: "idle" });
        return;
      }
      setState({ status: "error", error: error?.error });
    } catch {
      setState({ status: "error" });
    }
  }

  return { state, report, verify };
}

/** The registry's hash chain headers around `seq`, no payload (decision 24). */
export function useLedgerHeaders(seq: number): Loaded<LedgerHeaderPage> {
  return useLoaded<LedgerHeaderPage>(() => ledgerHeaders(seq), `headers#${seq}`);
}
