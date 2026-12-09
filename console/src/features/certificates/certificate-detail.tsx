"use client";

// One certificate with its signed body (SPEC 7 scene 2; SPEC_DECISIONS 88). The bank checked the
// signature and the body hash; the page shows its answer and the values as text. The console
// recomputes and verifies nothing. Laid out as the design's Certificate screen: the bank's verified
// answer first, then the fixed record, then the signature and the signed body.
import { useParams } from "next/navigation";

import { PageHeader, SectionHead } from "@/components/layout/page-header";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { Fact, StatusBanner } from "@/components/status/status-banner";
import { isUuid } from "@/lib/format";

import { CertificateRecord } from "./certificate-record";
import { useCertificateDetail } from "./use-certificates";
import { verifiedWord } from "./verified-pill";

const TITLE = "Certificate";
const SUBTITLE = "What the registry signed for this tape.";

function Detail({ certificateId }: { certificateId: string }) {
  const loaded = useCertificateDetail(certificateId);
  if (loaded.status === "loading") return <LoadingState what="the certificate" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const { certificate, body, signature } = loaded.data;
  return (
    <div className="flex flex-col gap-5">
      <StatusBanner
        status={verifiedWord(certificate)}
        tone={certificate.verified ? "good" : "problem"}
        title={
          certificate.verified
            ? "Signed by the registry and verified by this bank"
            : "This bank could not verify the registry's signature"
        }
      >
        <Fact label="Verified">
          <span data-testid="certificate-verified" className="font-mono">
            <span className="sr-only">{verifiedWord(certificate)}, </span>
            {certificate.verified_at}
          </span>
        </Fact>
        <Fact label="Failure reason">
          <span className="font-mono" data-testid="certificate-failure">
            {certificate.failure_reason ?? "none"}
          </span>
        </Fact>
        <Fact label="Signing key">
          <span className="font-mono">{certificate.signing_key_id}</span>
        </Fact>
      </StatusBanner>
      <CertificateRecord certificate={certificate} />
      <section aria-labelledby="body-heading" className="op-card">
        <SectionHead
          id="body-heading"
          title="Signed body"
          note="This bank's own codes and member id, as the registry signed them."
        />
        <p className="mb-4 text-sm text-ink-2">
          Signature{" "}
          <span className="font-mono break-all text-ink" data-testid="certificate-signature">
            {signature}
          </span>
        </p>
        <pre
          tabIndex={0}
          aria-label="Signed certificate body"
          className="max-h-96 overflow-auto rounded-[10px] border border-line bg-subtle p-4 font-mono text-[13px] leading-5"
          data-testid="certificate-body"
        >
          {JSON.stringify(body, null, 2)}
        </pre>
      </section>
    </div>
  );
}

export function CertificateDetailScreen() {
  const { certificateId } = useParams<{ certificateId: string }>();
  return (
    <>
      <PageHeader
        title={TITLE}
        subtitle={SUBTITLE}
        crumbs={[{ label: "Certificates", href: "/certificates" }, { label: "Certificate" }]}
      />
      {isUuid(certificateId) ? (
        <Detail certificateId={certificateId} />
      ) : (
        <p role="alert" className="text-sm" data-testid="not-found">
          No certificate has this id.
        </p>
      )}
    </>
  );
}
