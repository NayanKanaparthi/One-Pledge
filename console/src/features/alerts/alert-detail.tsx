"use client";

// One alert (SPEC 7 scenes 3 and 4; SPEC_DECISIONS 89, 92): only fields the contract names, as
// returned. Laid out as the design's alert screen: a status banner with the match, how it matched,
// the review, and a properties rail. Nothing here can name, colour or hint at another bank.
import { useParams } from "next/navigation";
import { useState, type ReactNode } from "react";

import { PropertiesRail } from "@/components/detail/properties-rail";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { Fact, StatusBanner } from "@/components/status/status-banner";
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import { MonoValue } from "@/components/value/mono-value";
import { formatTime, isUuid } from "@/lib/format";

import { MatchTag } from "./alert-columns";
import { MatchDetail } from "./match-detail";
import { ReviewActions } from "./review-actions";
import { useAlert, type Alert } from "./use-alerts";

function text(value: unknown): string {
  return value === null || value === undefined ? "none" : String(value);
}

function Plain({ id, children }: { id: string; children: ReactNode }) {
  return (
    <span className="font-mono text-sm break-all" data-testid={id}>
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
    { label: "Received", value: <Plain id="alert-received">{text(alert.received_at)}</Plain> },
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

const MATCH_WORDS: Readonly<Record<Alert["match_kind"], string>> = {
  EXACT: "Exact match on this bank's loan",
  LIKELY: "Likely match on this bank's loan",
};

const TITLE = "Alert";
const SUBTITLE = "Review the match and record the bank's position.";

function Detail({ alertId }: { alertId: string }) {
  const loaded = useAlert(alertId);
  const [after, setAfter] = useState<Alert>();
  if (loaded.status === "loading") return <LoadingState what="the alert" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const alert = after ?? loaded.data;
  return (
    <div className="flex flex-col gap-6">
      <StatusBanner status={alert.status} title={MATCH_WORDS[alert.match_kind] ?? alert.match_kind}>
        <Fact label="Match">
          <MatchTag alert={alert} prefix="" />
        </Fact>
        <Fact label="This bank is the">
          <Tag value={alert.role} />
        </Fact>
        <Fact label="Case">
          <span className="font-mono">{alert.case_status}</span>
        </Fact>
        <Fact label="Received">
          <span className="font-mono">{formatTime(alert.received_at)}</span>
        </Fact>
      </StatusBanner>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_18.75rem]">
        <div className="flex min-w-0 flex-col gap-6">
          <MatchDetail alert={alert} />
          <ReviewActions
            key={`${alert.status}#${alert.bank_position}`}
            alert={alert}
            onChange={setAfter}
          />
        </div>
        <PropertiesRail
          title="Properties"
          items={properties(alert)}
          footer="The registry never says which member holds the other pledge. This screen has no field for it, by design."
        />
      </div>
    </div>
  );
}

export function AlertDetailScreen() {
  const { alertId } = useParams<{ alertId: string }>();
  const crumbs = [{ label: "Alerts", href: "/alerts" }, { label: "Alert" }];
  return (
    <>
      <PageHeader title={TITLE} subtitle={SUBTITLE} crumbs={crumbs} />
      {isUuid(alertId) ? (
        <Detail key={alertId} alertId={alertId} />
      ) : (
        <p role="alert" className="text-sm" data-testid="not-found">
          No alert has this id.
        </p>
      )}
    </>
  );
}
