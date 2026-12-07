"use client";

// The integrity feature's data hook for the registry sync (SPEC_DECISIONS 91): POST
// /v1/registry/sync on the tab's bank. The report calls (integrity, verify) come with the Auditor
// screen in WP13.
import { useState } from "react";

import { useBankSession } from "@/features/auth/session-provider";
import type { ActionState } from "@/features/tapes/use-tapes";
import type { components } from "@/generated/bank_agent";

export type SyncResult = components["schemas"]["SyncResult"];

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
