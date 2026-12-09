"use client";

// The Certificates screen (SPEC 7 scene 1; SPEC_DECISIONS 78): every certificate, or one
// submission's with ?submission_id=<uuid>. Any other value is refused before a call is made.
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { isUuid } from "@/lib/format";

import { CertificateList } from "./certificate-list";
import { useCertificates } from "./use-certificates";

function Certificates({ submissionId }: { submissionId?: string }) {
  const { state, setOffset } = useCertificates(submissionId);
  return (
    <CertificateList
      state={state}
      onOffsetChange={setOffset}
      emptyMessage={
        submissionId
          ? "The bank holds no certificate for this submission yet."
          : "The bank holds no certificate yet."
      }
    />
  );
}

export function CertificatesScreen() {
  const filter = useSearchParams().get("submission_id");
  return (
    <>
      <PageHeader
        title="Certificates"
        subtitle="Signed by the registry, received and verified by this bank."
      />
      {filter === null ? (
        <Certificates />
      ) : isUuid(filter) ? (
        <>
          <p className="mb-4 text-sm" data-testid="certificates-filter">
            For submission <span className="font-mono">{filter}</span>.{" "}
            <Link href={`/tapes/${filter}`} className="op-link">
              Open its progress
            </Link>
            {" or "}
            <Link href="/certificates" className="op-link">
              show all
            </Link>
            .
          </p>
          <Certificates submissionId={filter} />
        </>
      ) : (
        <p role="alert" className="text-sm" data-testid="not-found">
          No tape submission has this id.
        </p>
      )}
    </>
  );
}
