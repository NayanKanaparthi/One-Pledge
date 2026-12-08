"use client";

// One loan's lineage (SPEC 7 scene 5; SPEC_DECISIONS 23, 95): what the loan's state rests on, as the
// bank returned it. Held loans show a failed check, no registry request and no codes. The console
// judges nothing and renders no code, key or hash.
import { useParams } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusBanner } from "@/components/status/status-banner";
import { formatCents, isUuid } from "@/lib/format";

import { LineageStep } from "./lineage-step";
import { LoanAlerts } from "./loan-alerts";
import { useLoanLineage, type Loan } from "./use-loans";

const FIELDS: readonly { label: string; id: string; show: (l: Loan) => string | number }[] = [
  { label: "Lender loan number", id: "loan-number", show: (l) => l.lender_loan_number },
  { label: "VIN", id: "loan-vin", show: (l) => l.vin },
  { label: "Borrower", id: "loan-borrower", show: (l) => l.borrower_ref },
  { label: "Loan id", id: "loan-id", show: (l) => l.loan_id },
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

/** The banner's headline for each loan state: wording only, the state is the bank's. */
const STATE_WORDS: Readonly<Record<Loan["state"], string>> = {
  PENDING: "Not yet answered by the registry",
  HELD_LOCAL: "Stopped inside the bank",
  LOCKED: "Locked in the registry for this bank",
  CONFLICT: "Another registry member already holds this loan",
  RELEASED: "Released by this bank",
};

const TITLE = "Loan lineage";
const SUBTITLE = "Every step this loan took, from tape to registry.";

function Detail({ loanId }: { loanId: string }) {
  const loaded = useLoanLineage(loanId);
  if (loaded.status === "loading") return <LoadingState what="the loan" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const { loan, steps, tokens, alerts } = loaded.data;
  return (
    <div className="flex flex-col gap-6">
      <StatusBanner
        status={loan.state}
        pillTestId="loan-state"
        title={STATE_WORDS[loan.state] ?? loan.state}
      >
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true">Codes held</span>
          <span className="text-ink" data-testid="codes-held">
            <span className="sr-only">Registry codes held by this bank for this loan: </span>
            {tokens.length === 0 ? "none" : `${tokens.length} (not shown)`}
            <span className="sr-only">.</span>
          </span>
        </span>
      </StatusBanner>
      <dl className="op-card grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
        {FIELDS.map(({ label, id, show }) => (
          <div key={id} className="min-w-0">
            <dt className="text-sm text-ink-2">{label}</dt>
            <dd className="mt-1.5 font-mono text-sm break-all" data-testid={id}>
              {show(loan)}
            </dd>
          </div>
        ))}
      </dl>
      <section aria-labelledby="steps-heading" className="mt-4">
        <h2 id="steps-heading" className="mb-5 text-xl leading-7 font-semibold">
          What happened to this loan
        </h2>
        <div className="flex flex-col gap-10">
          {steps.map((step) => (
            <LineageStep key={step.submission_id} step={step} />
          ))}
        </div>
      </section>
      <section aria-labelledby="alerts-heading" className="border-t border-line pt-6">
        <h2 id="alerts-heading" className="mb-3 text-xl leading-7 font-semibold">
          Alerts
        </h2>
        <LoanAlerts alerts={alerts} />
      </section>
    </div>
  );
}

export function LoanLineageScreen() {
  const { loanId } = useParams<{ loanId: string }>();
  return (
    <>
      <PageHeader
        title={TITLE}
        subtitle={SUBTITLE}
        crumbs={[{ label: "Loans", href: "/loans" }, { label: "Loan" }]}
      />
      {isUuid(loanId) ? (
        <Detail key={loanId} loanId={loanId} />
      ) : (
        <p role="alert" className="text-sm" data-testid="not-found">
          No loan has this id.
        </p>
      )}
    </>
  );
}
