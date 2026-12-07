"use client";

// One loan's lineage (SPEC 7 scene 5; SPEC_DECISIONS 23, 95): what the loan's state rests on, as the
// bank returned it. Held loans show a failed check, no registry request and no codes. The console
// judges nothing and renders no code, key or hash.
import Link from "next/link";
import { useParams } from "next/navigation";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusBanner } from "@/components/status/status-banner";
import { StatusPill } from "@/components/status/status-pill";
import { formatCents, isUuid } from "@/lib/format";

import { LineageStep } from "./lineage-step";
import { useLoanLineage, type Loan } from "./use-loans";

const FIELDS: readonly {
  label: string;
  id: string;
  show: (l: Loan) => string | number;
  pill?: boolean;
}[] = [
  { label: "Loan", id: "loan-id", show: (l) => l.loan_id },
  { label: "State", id: "loan-state", show: (l) => l.state, pill: true },
  { label: "Lender loan number", id: "loan-number", show: (l) => l.lender_loan_number },
  { label: "VIN", id: "loan-vin", show: (l) => l.vin },
  { label: "Borrower", id: "loan-borrower", show: (l) => l.borrower_ref },
  { label: "Originated", id: "loan-originated", show: (l) => l.origination_date },
  {
    label: "Original amount",
    id: "loan-original",
    show: (l) => formatCents(l.original_amount_cents),
  },
  { label: "Balance", id: "loan-balance", show: (l) => formatCents(l.current_balance_cents) },
  { label: "Open alerts", id: "loan-alerts", show: (l) => l.open_alert_count },
  { label: "Updated at", id: "loan-updated", show: (l) => l.updated_at },
];

function Detail({ loanId }: { loanId: string }) {
  const loaded = useLoanLineage(loanId);
  if (loaded.status === "loading") return <LoadingState what="the loan" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const { loan, steps, tokens, alerts } = loaded.data;
  return (
    <>
      <div className="mt-6">
        <StatusBanner
          status={loan.state}
          title={
            <span className="flex flex-wrap items-center gap-2">
              Loan state <StatusPill value={loan.state} size="lg" />
            </span>
          }
        >
          <p data-testid="codes-held">
            {tokens.length === 0
              ? "Registry codes held by this bank for this loan: none."
              : `Registry codes held by this bank for this loan: ${tokens.length} (not shown).`}
          </p>
        </StatusBanner>
      </div>
      <dl className="op-card mt-6 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
        {FIELDS.map(({ label, id, show, pill }) => (
          <div key={id}>
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="mt-0.5 font-mono text-xs break-all">
              {pill ? (
                <StatusPill value={String(show(loan))} testId={id} />
              ) : (
                <span data-testid={id}>{show(loan)}</span>
              )}
            </dd>
          </div>
        ))}
      </dl>
      <h2 className="mt-8 text-lg font-semibold">Lineage: the tapes this loan appeared on</h2>
      {steps.map((step) => (
        <LineageStep key={step.submission_id} step={step} />
      ))}
      <h2 className="mt-8 text-lg font-semibold">Alerts</h2>
      {alerts.length === 0 ? (
        <p className="text-sm" data-testid="loan-alert-list">
          none
        </p>
      ) : (
        <ul className="mt-2 space-y-1 font-mono text-xs" data-testid="loan-alert-list">
          {alerts.map((a) => (
            <li key={a.alert_id} className="flex flex-wrap items-center gap-2">
              <Link href={`/alerts/${a.alert_id}`} className="underline">
                {a.alert_id}
              </Link>
              <span className="text-muted-foreground">{a.role},</span>
              <StatusPill value={a.status} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export function LoanLineageScreen() {
  const { loanId } = useParams<{ loanId: string }>();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Loan lineage</h1>
      {isUuid(loanId) ? (
        <Detail key={loanId} loanId={loanId} />
      ) : (
        <p role="alert" className="mt-4 text-sm" data-testid="not-found">
          No loan has this id.
        </p>
      )}
    </>
  );
}
