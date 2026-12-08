"use client";

// The row outcomes of one tape and the certificate counts beside its counts (SPEC 7 scene 2:
// "All clean. Certificate issued."; SPEC_DECISIONS 86, 87). Everything is as the bank returned it.
import Link from "next/link";
import { useParams } from "next/navigation";

import { PageHeader, SectionHead } from "@/components/layout/page-header";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusPill } from "@/components/status/status-pill";
import { ListView } from "@/components/table/list-view";
import { useSubmissionCertificates } from "@/features/certificates/use-certificates";
import { isUuid } from "@/lib/format";

import { CertificateComparison } from "./certificate-comparison";
import { ITEM_COLUMNS } from "./item-columns";
import { OutcomeSummary } from "./outcome-summary";
import { TapeCounts } from "./tape-counts";
import { TapeMeta } from "./tape-meta";
import { useTape, useTapeItems } from "./use-tapes";

const TITLE = "Tape row outcomes";
const SUBTITLE = "What happened to each row, and the certificate counts.";

function Items({ submissionId }: { submissionId: string }) {
  const tape = useTape(submissionId);
  const certificates = useSubmissionCertificates(submissionId);
  const items = useTapeItems(submissionId);
  const ready = tape.status === "ready" ? tape.data : undefined;
  return (
    <>
      <PageHeader
        title={TITLE}
        subtitle={SUBTITLE}
        crumbs={[
          { label: "Tapes", href: "/tapes" },
          { label: ready?.file_name ?? "Tape", href: `/tapes/${submissionId}` },
          { label: "Row outcomes" },
        ]}
        meta={
          ready ? (
            <TapeMeta tape={ready}>
              <StatusPill value={ready.status} testId="tape-status" />
              <Link href={`/tapes/${submissionId}`} className="op-link">
                Open its progress
              </Link>
            </TapeMeta>
          ) : null
        }
      />
      {tape.status === "loading" ? <LoadingState what="the tape" /> : null}
      {tape.status === "error" ? <ErrorState error={tape.error} /> : null}
      <div className="flex flex-col gap-10">
        {ready ? (
          <>
            <section aria-labelledby="counts-heading">
              <SectionHead
                id="counts-heading"
                title="Tape counts"
                note="As the bank reports them."
              />
              <TapeCounts counts={ready.counts} />
            </section>
            <section aria-labelledby="outcome-heading" className="op-card">
              <SectionHead id="outcome-heading" title="Outcome by loan state" />
              <OutcomeSummary submissionId={submissionId} counts={ready.counts} />
            </section>
            <section aria-labelledby="comparison-heading">
              <SectionHead id="comparison-heading" title="Certificate counts against tape counts" />
              <CertificateComparison counts={ready.counts} certificates={certificates} />
            </section>
          </>
        ) : null}
        <section aria-labelledby="rows-heading">
          <SectionHead id="rows-heading" title="Row outcomes" />
          <ListView
            state={items.state}
            caption="Row outcomes"
            columns={ITEM_COLUMNS}
            rowKey={(item) => item.raw_id}
            emptyMessage="This tape has no rows."
            onOffsetChange={items.setOffset}
          />
        </section>
      </div>
    </>
  );
}

export function TapeItemsScreen() {
  const { submissionId } = useParams<{ submissionId: string }>();
  if (isUuid(submissionId)) return <Items submissionId={submissionId} />;
  return (
    <>
      <PageHeader title={TITLE} subtitle={SUBTITLE} />
      <p role="alert" className="text-sm" data-testid="not-found">
        No tape submission has this id.
      </p>
    </>
  );
}
