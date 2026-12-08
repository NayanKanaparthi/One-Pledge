"use client";

// The progress screen of one tape (SPEC 7 scene 1): the stages the bank reports, its counts and the
// signed certificates as they appear (SPEC_DECISIONS 81 to 83). Everything shown is what the bank
// returned; Retry shows only for a FAILED tape and a role roles.ts allows. Laid out as the design's
// TapeProgress screen; each lead count opens that tape's loans in that state (SPEC_DECISIONS 152).
import Link from "next/link";
import { useParams } from "next/navigation";

import { PageHeader, SectionHead } from "@/components/layout/page-header";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { BUTTON } from "@/components/ui/controls";
import { canDo } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";
import { CertificateList } from "@/features/certificates/certificate-list";
import { isUuid } from "@/lib/format";

import { StageTrack, TapeStatus } from "./stage-track";
import { TapeCounts } from "./tape-counts";
import { TapeMeta } from "./tape-meta";
import { useCompletedOnScreen } from "./use-completed-on-screen";
import { useTapeProgress } from "./use-tapes";

const TITLE = "Tape progress";
const SUBTITLE = "Received, cleaned, checked, scrambled and locked.";

function Progress({ submissionId }: { submissionId: string }) {
  const { role } = useBankSession();
  const { progress, setCertificateOffset, checkAgain, retry, retryState } =
    useTapeProgress(submissionId);
  const { tape, failure } = progress;
  const completedHere = useCompletedOnScreen(tape);

  return (
    <>
      <PageHeader
        title={TITLE}
        subtitle={SUBTITLE}
        crumbs={[{ label: "Tapes", href: "/tapes" }, { label: tape?.file_name ?? "Tape" }]}
        meta={tape ? <TapeMeta tape={tape} /> : null}
      />
      {failure ? (
        <div className="mb-6 flex flex-col items-start gap-3">
          <ErrorState error={failure.error} />
          <button type="button" className={BUTTON} onClick={checkAgain}>
            Check again
          </button>
        </div>
      ) : null}
      {!tape && !failure ? <LoadingState what="the tape" /> : null}
      {tape ? (
        <div className="flex flex-col gap-10">
          <section aria-labelledby="stages-heading" className="op-card">
            <div className="mb-7 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-4">
                <h2 id="stages-heading" className="text-xl leading-7 font-semibold">
                  Stages
                </h2>
                <TapeStatus tape={tape} />
              </div>
              <p className="text-sm leading-5 text-ink-2" role="status" data-testid="poll-state">
                {progress.polling
                  ? "Checking with the bank every second."
                  : "Not checking for changes."}
              </p>
            </div>
            <StageTrack tape={tape} />
            {tape.status === "FAILED" && canDo(role, "RETRY_TAPE") ? (
              <div className="mt-5 flex flex-col items-start gap-3">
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
          <section aria-labelledby="counts-heading">
            <SectionHead
              id="counts-heading"
              title="Counts"
              note="As the bank reports them. Each lead count opens the matching loans."
              action={
                <Link
                  href={`/tapes/${submissionId}/items`}
                  className="op-link text-[15px]"
                  data-testid="items-link"
                >
                  Row outcomes and certificate counts
                </Link>
              }
            />
            <TapeCounts counts={tape.counts} submissionId={submissionId} animate={completedHere} />
          </section>
          <section aria-labelledby="certificates-heading">
            <SectionHead
              id="certificates-heading"
              title="Signed certificates"
              note="One per batch of up to 500 loans."
            />
            <CertificateList
              state={progress.certificates}
              onOffsetChange={setCertificateOffset}
              emptyMessage="No certificate for this tape yet."
            />
          </section>
        </div>
      ) : null}
    </>
  );
}

export function TapeProgress() {
  const { submissionId } = useParams<{ submissionId: string }>();
  if (isUuid(submissionId)) return <Progress submissionId={submissionId} />;
  return (
    <>
      <PageHeader title={TITLE} subtitle={SUBTITLE} />
      <p role="alert" className="text-sm" data-testid="not-found">
        No tape submission has this id.
      </p>
    </>
  );
}
