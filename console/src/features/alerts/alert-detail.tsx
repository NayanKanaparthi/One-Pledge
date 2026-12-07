"use client";

// One alert (SPEC 7 scenes 3 and 4; SPEC_DECISIONS 89, 92): only fields the contract names, as
// returned. Laid out as the brief's three parts (DESIGN_DIRECTION 4.4): a status banner, how it
// matched, and a properties rail. Nothing here can name, colour or hint at another bank.
import { useParams } from "next/navigation";
import { useState, type ReactNode } from "react";

import { PropertiesRail } from "@/components/detail/properties-rail";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusBanner } from "@/components/status/status-banner";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { MonoValue } from "@/components/value/mono-value";
import { isUuid } from "@/lib/format";

import { MatchDetail } from "./match-detail";
import { ReviewActions } from "./review-actions";
import { useAlert, type Alert } from "./use-alerts";

function text(value: unknown): string {
  return value === null || value === undefined ? "none" : String(value);
}

function Plain({ id, children }: { id: string; children: ReactNode }) {
  return (
    <span className="font-mono text-xs break-all" data-testid={id}>
      {children}
    </span>
  );
}

function properties(alert: Alert) {
  return [
    {
      label: "Loan",
      value: <MonoValue value={alert.loan_id} label="loan id" testId="alert-loan" />,
    },
    { label: "Role", value: <Tag value={alert.role} testId="alert-role" /> },
    { label: "Status", value: <StatusPill value={alert.status} testId="alert-status" /> },
    {
      label: "Case status",
      value: <StatusPill value={alert.case_status} testId="alert-case-status" />,
    },
    {
      label: "Bank position",
      value: <Plain id="alert-position">{text(alert.bank_position)}</Plain>,
    },
    { label: "Note", value: <Plain id="alert-note">{text(alert.note)}</Plain> },
    { label: "Received at", value: <Plain id="alert-received">{text(alert.received_at)}</Plain> },
    {
      label: "Reviewed by",
      value: <Plain id="alert-reviewed-by">{text(alert.reviewed_by)}</Plain>,
    },
    {
      label: "Reviewed at",
      value: <Plain id="alert-reviewed-at">{text(alert.reviewed_at)}</Plain>,
    },
  ];
}

function Detail({ alertId }: { alertId: string }) {
  const loaded = useAlert(alertId);
  const [after, setAfter] = useState<Alert>();
  if (loaded.status === "loading") return <LoadingState what="the alert" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const alert = after ?? loaded.data;
  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <div className="min-w-0 space-y-6">
        <StatusBanner
          status={alert.match_kind}
          title={
            <span className="flex flex-wrap items-center gap-2">
              <StatusPill value={alert.match_kind} size="lg" /> match on this bank&apos;s loan
            </span>
          }
        >
          <p className="flex flex-wrap items-center gap-2">
            Alert status <StatusPill value={alert.status} />
            <span aria-hidden="true">·</span> matched by <Tag value={alert.match_basis} />
          </p>
        </StatusBanner>
        <MatchDetail alert={alert} />
        <ReviewActions
          key={`${alert.status}#${alert.bank_position}`}
          alert={alert}
          onChange={setAfter}
        />
      </div>
      <PropertiesRail title="Properties" items={properties(alert)} />
    </div>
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
