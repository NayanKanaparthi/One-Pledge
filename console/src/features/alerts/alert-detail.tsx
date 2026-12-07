"use client";

// One alert (SPEC 7 scene 3; SPEC_DECISIONS 89): only fields the contract names, as returned. The
// match basis and the fields that agreed are WP9's. Nothing here can name another bank.
import { useParams } from "next/navigation";
import { useState } from "react";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { isUuid } from "@/lib/format";

import { ReviewActions } from "./review-actions";
import { useAlert, type Alert } from "./use-alerts";

const FIELDS: readonly { key: keyof Alert; label: string; id: string }[] = [
  { key: "loan_id", label: "Loan", id: "loan" },
  { key: "role", label: "Role", id: "role" },
  { key: "match_kind", label: "Match", id: "match-kind" },
  { key: "status", label: "Status", id: "status" },
  { key: "case_status", label: "Case status", id: "case-status" },
  { key: "bank_position", label: "Bank position", id: "position" },
  { key: "note", label: "Note", id: "note" },
  { key: "received_at", label: "Received at", id: "received" },
  { key: "reviewed_by", label: "Reviewed by", id: "reviewed-by" },
  { key: "reviewed_at", label: "Reviewed at", id: "reviewed-at" },
];

function Detail({ alertId }: { alertId: string }) {
  const loaded = useAlert(alertId);
  const [after, setAfter] = useState<Alert>();
  if (loaded.status === "loading") return <LoadingState what="the alert" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const alert = after ?? loaded.data;
  return (
    <>
      <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        {FIELDS.map(({ key, label, id }) => (
          <div key={key}>
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-mono text-xs break-all" data-testid={`alert-${id}`}>
              {alert[key] === null ? "none" : String(alert[key])}
            </dd>
          </div>
        ))}
      </dl>
      <section aria-labelledby="explanation-heading" className="mt-6">
        <h2 id="explanation-heading" className="mb-2 text-lg font-semibold">
          What the registry reported
        </h2>
        <p className="max-w-prose text-sm" data-testid="alert-explanation">
          {alert.explanation_text}
        </p>
      </section>
      <ReviewActions
        key={`${alert.status}#${alert.bank_position}`}
        alert={alert}
        onChange={setAfter}
      />
    </>
  );
}

export function AlertDetailScreen() {
  const { alertId } = useParams<{ alertId: string }>();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Alert</h1>
      {isUuid(alertId) ? (
        <Detail key={alertId} alertId={alertId} />
      ) : (
        <p role="alert" className="mt-4 text-sm" data-testid="not-found">
          No alert has this id.
        </p>
      )}
    </>
  );
}
