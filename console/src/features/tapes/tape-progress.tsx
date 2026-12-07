"use client";

// The progress screen of one tape (SPEC 7 scene 1): the stages the bank reports, its counts and the
// signed certificates as they appear (SPEC_DECISIONS 81 to 83). Everything shown is what the bank
// returned; Retry shows only for a FAILED tape and a role roles.ts allows.
import Link from "next/link";
import { useParams } from "next/navigation";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";
import { CertificateList } from "@/features/certificates/certificate-list";
import { isUuid } from "@/lib/format";
import { BUTTON } from "@/components/ui/controls";

import { StageTrack } from "./stage-track";
import { TapeCounts } from "./tape-counts";
import { useTapeProgress } from "./use-tapes";

function Progress({ submissionId }: { submissionId: string }) {
  const { role } = useBankSession();
  const { progress, setCertificateOffset, checkAgain, retry, retryState } =
    useTapeProgress(submissionId);
  const { tape, failure } = progress;

  return (
    <>
      {tape ? (
        <p className="mt-2 text-sm text-muted-foreground" data-testid="tape-header">
          <span className="font-mono text-foreground">{tape.file_name}</span>, {tape.kind}, as of{" "}
          {tape.as_of_date}, {tape.row_count} rows, uploaded{" "}
          <span className="font-mono">{tape.uploaded_at}</span>
        </p>
      ) : null}
      <p className="mt-1 text-xs text-muted-foreground" role="status" data-testid="poll-state">
        {progress.polling ? "Checking with the bank every second." : "Not checking for changes."}
      </p>
      {failure ? (
        <div className="mt-4 space-y-2">
          <ErrorState error={failure.error} />
          <button type="button" className={BUTTON} onClick={checkAgain}>
            Check again
          </button>
        </div>
      ) : null}
      {!tape && !failure ? <LoadingState what="the tape" /> : null}
      {tape ? (
        <>
          <section aria-labelledby="stages-heading" className="op-card mt-6">
            <h2 id="stages-heading" className="mb-4 text-lg font-semibold">
              Stages
            </h2>
            <StageTrack tape={tape} />
            {tape.status === "FAILED" && canDo(role, "RETRY_TAPE") ? (
              <div className="mt-3 space-y-2">
                <button
                  type="button"
                  className={BUTTON}
                  onClick={retry}
                  disabled={retryState.status === "submitting"}
                  data-testid="retry-tape"
                >
                  Retry
                </button>
                {retryState.status === "error" ? <ErrorState error={retryState.error} /> : null}
              </div>
            ) : null}
          </section>
          <section aria-labelledby="counts-heading" className="mt-8">
            <h2 id="counts-heading" className="mb-3 text-lg font-semibold">
              Counts
            </h2>
            <TapeCounts counts={tape.counts} />
            <p className="mt-3 text-sm">
              <Link
                href={`/tapes/${submissionId}/items`}
                className="underline"
                data-testid="items-link"
              >
                Row outcomes and certificate counts
              </Link>
            </p>
          </section>
          <section aria-labelledby="certificates-heading" className="mt-8">
            <h2 id="certificates-heading" className="mb-3 text-lg font-semibold">
              Signed certificates
            </h2>
            <CertificateList
              state={progress.certificates}
              onOffsetChange={setCertificateOffset}
              emptyMessage="No certificate for this tape yet."
            />
          </section>
        </>
      ) : null}
    </>
  );
}

export function TapeProgress() {
  const { submissionId } = useParams<{ submissionId: string }>();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Tape progress</h1>
      {isUuid(submissionId) ? (
        <Progress submissionId={submissionId} />
      ) : (
        <p role="alert" className="mt-4 text-sm" data-testid="not-found">
          No tape submission has this id.
        </p>
      )}
    </>
  );
}
