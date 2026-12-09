"use client";

// Turns a one-shot fetcher into what a detail page shows (SPEC 6.3; SPEC_DECISIONS 84, 86): loading,
// the contract error, or the data as the bank returned it. The fetcher calls the typed client.
import { useEffect, useEffectEvent, useState } from "react";

import type { ContractError } from "@/components/table/list-state";

export type Loaded<Data> =
  | { status: "loading" }
  | { status: "error"; error?: ContractError }
  | { status: "ready"; data: Data };

/** What a typed client call answered: the data, or the contract error body. */
export interface OneAnswer<Data> {
  data?: Data;
  error?: { error: ContractError };
}

/**
 * Fetches once whenever `key` changes. A thrown fetch is shown as "did not answer", as in
 * `usePagedList`.
 */
export function useLoaded<Data>(
  fetchOne: () => Promise<OneAnswer<Data>>,
  key: string,
): Loaded<Data> {
  const [answer, setAnswer] = useState<{ key: string; state: Loaded<Data> } | null>(null);
  const load = useEffectEvent(() => fetchOne());

  useEffect(() => {
    let active = true;
    load().then(
      ({ data, error }) => {
        if (!active) return;
        setAnswer({
          key,
          state:
            data !== undefined
              ? { status: "ready", data }
              : { status: "error", error: error?.error },
        });
      },
      () => active && setAnswer({ key, state: { status: "error" } }),
    );
    return () => {
      active = false;
    };
  }, [key]);

  return answer?.key === key ? answer.state : { status: "loading" };
}
