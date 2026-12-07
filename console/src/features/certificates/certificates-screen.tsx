"use client";

// The Certificates screen (SPEC 7 scene 1; SPEC_DECISIONS 78): every certificate, or one
// submission's with ?submission_id=<uuid>. Any other value is refused before a call is made.
import Link from "next/link";
import { useSearchParams } from "next/navigation";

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
      <h1 className="text-2xl font-semibold tracking-tight">Certificates</h1>
      <p className="mt-2 mb-4 max-w-prose text-muted-foreground">
        Certificates the registry signed and this bank received and verified.
      </p>
      {filter === null ? (
        <Certificates />
      ) : isUuid(filter) ? (
        <>
          <p className="mb-4 text-sm" data-testid="certificates-filter">
            For submission <span className="font-mono">{filter}</span>.{" "}
            <Link href={`/tapes/${filter}`} className="underline">
              Open its progress
            </Link>
            {" or "}
            <Link href="/certificates" className="underline">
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
