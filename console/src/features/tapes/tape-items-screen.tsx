"use client";

// The row outcomes of one tape and the certificate counts beside its counts (SPEC 7 scene 2:
// "All clean. Certificate issued."; SPEC_DECISIONS 86, 87). Everything is as the bank returned it.
import Link from "next/link";
import { useParams } from "next/navigation";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { ListView } from "@/components/table/list-view";
import { useSubmissionCertificates } from "@/features/certificates/use-certificates";
import { isUuid } from "@/lib/format";

import { CertificateComparison } from "./certificate-comparison";
import { ITEM_COLUMNS } from "./item-columns";
import { OutcomeSummary } from "./outcome-summary";
import { TapeCounts } from "./tape-counts";
import { useTape, useTapeItems } from "./use-tapes";

function Items({ submissionId }: { submissionId: string }) {
  const tape = useTape(submissionId);
  const certificates = useSubmissionCertificates(submissionId);
  const items = useTapeItems(submissionId);
  return (
    <>
      {tape.status === "loading" ? <LoadingState what="the tape" /> : null}
      {tape.status === "error" ? <ErrorState error={tape.error} /> : null}
      {tape.status === "ready" ? (
        <>
          <p className="mt-2 text-sm text-muted-foreground" data-testid="tape-header">
            {tape.data.file_name}, {tape.data.kind}, as of {tape.data.as_of_date}, status{" "}
            <span data-testid="tape-status">{tape.data.status}</span>.{" "}
            <Link href={`/tapes/${submissionId}`} className="underline">
              Open its progress
            </Link>
          </p>
          <section aria-labelledby="counts-heading" className="mt-6">
            <h2 id="counts-heading" className="mb-3 text-lg font-semibold">
              Tape counts
            </h2>
            <TapeCounts counts={tape.data.counts} />
          </section>
          <section aria-labelledby="outcome-heading" className="mt-8">
            <h2 id="outcome-heading" className="mb-3 text-lg font-semibold">
              Outcome by loan state
            </h2>
            <OutcomeSummary submissionId={submissionId} counts={tape.data.counts} />
          </section>
          <section aria-labelledby="comparison-heading" className="mt-8">
            <h2 id="comparison-heading" className="mb-3 text-lg font-semibold">
              Certificate counts against tape counts
            </h2>
            <CertificateComparison counts={tape.data.counts} certificates={certificates} />
          </section>
        </>
      ) : null}
      <section aria-labelledby="rows-heading" className="mt-8">
        <h2 id="rows-heading" className="mb-3 text-lg font-semibold">
          Row outcomes
        </h2>
        <ListView
          state={items.state}
          caption="Row outcomes"
          columns={ITEM_COLUMNS}
          rowKey={(item) => item.raw_id}
          emptyMessage="This tape has no rows."
          onOffsetChange={items.setOffset}
        />
      </section>
    </>
  );
}

export function TapeItemsScreen() {
  const { submissionId } = useParams<{ submissionId: string }>();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Tape row outcomes</h1>
      {isUuid(submissionId) ? (
        <Items submissionId={submissionId} />
      ) : (
        <p role="alert" className="mt-4 text-sm" data-testid="not-found">
          No tape submission has this id.
        </p>
      )}
    </>
  );
}
