"use client";

// The Auditor screen (SPEC 7 scene 9; SPEC_DECISIONS 6, 9, 10, 24, 113): the bank's integrity
// report, a Verify button that asks the bank to re-verify everything from seq 1, and, when the
// registry chain breaks, the ledger headers around the first bad entry with that entry marked. The
// bank recomputes the chain; the console only shows its answer.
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

function Report({ report }: { report: IntegrityReport }) {
  const bad = report.registry_chain.failures.flatMap((f) =>
    f.first_bad_event_seq === null ? [] : [f.first_bad_event_seq],
  );
  return (
    <>
      <p className="flex items-center gap-2 text-sm">
        <span className="text-muted-foreground">Integrity report of this bank</span>
        <StatusPill value={report.status} testId="integrity-status" />
      </p>
      <p className="mt-1 text-sm text-muted-foreground" data-testid="integrity-times">
        Report generated {report.generated_at}. Last deep verification:{" "}
        {report.last_deep_verification_at ?? "never"}.
      </p>
      <ChainSection chain={report.registry_chain} />
      {bad.length > 0 ? <LedgerAround key={bad[0]} seq={bad[0]!} marked={bad} /> : null}
      <SectionStatuses report={report} />
    </>
  );
}

export function AuditorScreen() {
  const { role } = useBankSession();
  const stored = useIntegrityReport();
  const { state, report, verify } = useVerify();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Auditor</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted-foreground">
        The bank re-verifies the registry&apos;s hash chain from seq 1, its stored certificates and
        checkpoints, and its own records.
      </p>
      {canDo(role, "VERIFY_INTEGRITY") ? (
        <div className="mb-6">
          <button
            type="button"
            data-testid="verify-integrity"
            disabled={state.status === "submitting"}
            onClick={() => void verify()}
            className={PRIMARY_BUTTON}
          >
            {state.status === "submitting" ? "Verifying" : "Verify now"}
          </button>
          {state.status === "error" ? (
            <div className="mt-3">
              <ErrorState error={state.error} />
            </div>
          ) : null}
        </div>
      ) : null}
      {report ? (
        <Report report={report} />
      ) : (
        <>
          {stored.status === "loading" ? <LoadingState what="the integrity report" /> : null}
          {stored.status === "error" ? <ErrorState error={stored.error} /> : null}
          {stored.status === "ready" ? <Report report={stored.data} /> : null}
        </>
      )}
    </>
  );
}
