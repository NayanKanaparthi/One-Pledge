"use client";

// The alerts feature's data hooks (SPEC 7 scene 3; SPEC_DECISIONS 84, 89, 90): this bank's alert
// list, one alert, and the review action, all on the tab's bank through the typed client.
import { useState } from "react";

import { useBankSession } from "@/features/auth/session-provider";
import type { ActionState } from "@/features/tapes/use-tapes";
import type { components } from "@/generated/bank_agent";
import { useLoaded, type Loaded } from "@/lib/use-loaded";
import { usePagedList, type PagedList } from "@/lib/use-paged-list";

export type Alert = components["schemas"]["Alert"];
export type AlertReviewRequest = components["schemas"]["AlertReviewRequest"];

/** The bank's alerts, newest first as it orders them. A new `round` (after a sync) reloads page one. */
export function useAlerts(round = 0): PagedList<Alert> {
  const { client } = useBankSession();
  return usePagedList<Alert>(
    (offset) => client.GET("/v1/alerts", { params: { query: { offset } } }),
    `alerts#${round}`,
  );
}

/** One alert as the bank returned it. A 404 is the bank's answer for an alert that is not its own. */
export function useAlert(alertId: string): Loaded<Alert> {
  const { client } = useBankSession();
  return useLoaded<Alert>(
    () => client.GET("/v1/alerts/{alert_id}", { params: { path: { alert_id: alertId } } }),
    `alert#${alertId}`,
  );
}

/** POST /v1/alerts/{id}/review; resolves to the alert after the action, or undefined on failure. */
export function useAlertReview(alertId: string) {
  const { client } = useBankSession();
  const [state, setState] = useState<ActionState>({ status: "idle" });

  async function review(body: AlertReviewRequest): Promise<Alert | undefined> {
    setState({ status: "submitting" });
    try {
      const { data, error } = await client.POST("/v1/alerts/{alert_id}/review", {
        params: { path: { alert_id: alertId } },
        body,
      });
      if (data) {
        setState({ status: "idle" });
        return data;
      }
      setState({ status: "error", error: error?.error });
    } catch {
      setState({ status: "error" });
    }
    return undefined;
  }

  return { state, review };
}
