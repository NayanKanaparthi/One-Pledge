"use client";

// The Auditor screen (SPEC 7 scene 9; SPEC_DECISIONS 6, 9, 10, 24, 113): the bank's integrity
// report, a Verify button that asks the bank to re-verify everything from seq 1, and, when the
// registry chain breaks, the ledger headers around the first bad entry with that entry marked. The
// bank recomputes the chain; the console only shows its answer.
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusPill } from "@/components/status/status-pill";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";

import { ChainSection } from "./chain-section";
import { LedgerAround } from "./ledger-around";
import { SectionStatuses } from "./section-statuses";
import { useIntegrityReport, useVerify, type IntegrityReport } from "./use-integrity";
import { PRIMARY_BUTTON } from "@/components/ui/controls";
import { formatTime } from "@/lib/format";

function Report({ report }: { report: IntegrityReport }) {
  const bad = report.registry_chain.failures.flatMap((f) =>
    f.first_bad_event_seq === null ? [] : [f.first_bad_event_seq],
  );
  return (
    <div className="flex flex-col gap-6">
      <ChainSection chain={report.registry_chain} />
      {bad.length > 0 ? <LedgerAround key={bad[0]} seq={bad[0]!} marked={bad} /> : null}
      <SectionStatuses report={report} />
    </div>
  );
}

function ReportMeta({ report }: { report: IntegrityReport }) {
  return (
    <p className="flex flex-wrap items-center gap-x-6 gap-y-2" data-testid="integrity-times">
      <span>
        Last deep verification{" "}
        <span className="font-mono text-ink">
          {report.last_deep_verification_at
            ? formatTime(report.last_deep_verification_at)
            : "never"}
        </span>
      </span>
      <span className="inline-flex items-center gap-2">
        Report <StatusPill value={report.status} testId="integrity-status" />
      </span>
      <span className="sr-only">Report generated {report.generated_at}.</span>
    </p>
  );
}

export function AuditorScreen() {
  const { role } = useBankSession();
  const stored = useIntegrityReport();
  const { state, report, verify } = useVerify();
  const shown = report ?? (stored.status === "ready" ? stored.data : undefined);
  return (
    <>
      <PageHeader
        title="Auditor"
        subtitle="Check that the ledger has not been changed."
        meta={shown ? <ReportMeta report={shown} /> : null}
        action={
          canDo(role, "VERIFY_INTEGRITY") ? (
            <button
              type="button"
              data-testid="verify-integrity"
              disabled={state.status === "submitting"}
              onClick={() => void verify()}
              className={PRIMARY_BUTTON}
            >
              {state.status === "submitting" ? "Verifying" : "Verify now"}
            </button>
          ) : undefined
        }
      />
      {state.status === "error" ? (
        <div className="mb-6">
          <ErrorState error={state.error} />
        </div>
      ) : null}
      {shown ? <Report report={shown} /> : null}
      {!report && stored.status === "loading" ? <LoadingState what="the integrity report" /> : null}
      {!report && stored.status === "error" ? <ErrorState error={stored.error} /> : null}
    </>
  );
}
