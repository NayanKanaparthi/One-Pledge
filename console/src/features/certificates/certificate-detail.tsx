"use client";

// One certificate with its signed body (SPEC 7 scene 2; SPEC_DECISIONS 88). The bank checked the
// signature and the body hash; the page shows its answer and the values as text. The console
// recomputes and verifies nothing. A fixed record (DESIGN_DIRECTION 4.3): the bank's verified answer
// first, then ids and hashes in mono with copy, in the same order on every certificate.
import { useParams } from "next/navigation";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusBanner } from "@/components/status/status-banner";
import { StatusPill } from "@/components/status/status-pill";
import { MonoValue } from "@/components/value/mono-value";
import { isUuid } from "@/lib/format";

import { useCertificateDetail, type Certificate } from "./use-certificates";

const FIELDS: readonly { key: keyof Certificate; label: string }[] = [
  { key: "certificate_id", label: "Certificate" },
  { key: "submission_id", label: "Tape submission" },
  { key: "registry_submission_id", label: "Registry submission" },
  { key: "request_id", label: "Registry request" },
  { key: "kind", label: "Kind" },
  { key: "as_of_seq", label: "As of seq" },
  { key: "issued_at", label: "Issued at" },
  { key: "received_at", label: "Received at" },
  { key: "signing_key_id", label: "Signing key" },
  { key: "body_hash", label: "Body hash" },
];

function Detail({ certificateId }: { certificateId: string }) {
  const loaded = useCertificateDetail(certificateId);
  if (loaded.status === "loading") return <LoadingState what="the certificate" />;
  if (loaded.status === "error") return <ErrorState error={loaded.error} />;
  const { certificate, body, signature } = loaded.data;
  return (
    <>
      <div className="mt-6">
        <StatusBanner
          status={certificate.verified ? "Yes" : "No"}
          tone={certificate.verified ? "good" : "problem"}
          title="Verified by the bank"
        >
          <p data-testid="certificate-verified" className="flex flex-wrap items-center gap-2">
            <StatusPill
              value={certificate.verified ? "Yes" : "No"}
              tone={certificate.verified ? "good" : "problem"}
            />
            <span className="sr-only">, </span>
            <span className="font-mono text-xs">{certificate.verified_at}</span>
            {certificate.failure_reason ? (
              <>
                <span className="sr-only">, </span>
                <span className="font-mono text-xs">{certificate.failure_reason}</span>
              </>
            ) : null}
          </p>
        </StatusBanner>
      </div>
      <dl
        className="op-card mt-6 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2"
        data-testid="certificate-fields"
      >
        {FIELDS.map(({ key, label }) => (
          <div key={key} className="min-w-0">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="mt-0.5">
              <MonoValue value={String(certificate[key])} label={label} testId={`field-${key}`} />
            </dd>
          </div>
        ))}
      </dl>
      <section aria-labelledby="signature-heading" className="op-card mt-6">
        <h2 id="signature-heading" className="mb-2 text-lg font-semibold">
          Signature
        </h2>
        <p className="mb-2 text-sm text-muted-foreground">
          The bank checked this signature against the registry key it was configured with. The
          console shows it and checks nothing.
        </p>
        <p className="font-mono text-xs break-all" data-testid="certificate-signature">
          {signature}
        </p>
      </section>
      <section aria-labelledby="body-heading" className="op-card mt-6">
        <h2 id="body-heading" className="mb-2 text-lg font-semibold">
          Signed body
        </h2>
        <pre
          tabIndex={0}
          aria-label="Signed certificate body"
          className="max-h-96 overflow-auto rounded-lg bg-muted p-3 text-xs"
          data-testid="certificate-body"
        >
          {JSON.stringify(body, null, 2)}
        </pre>
      </section>
    </>
  );
}

export function CertificateDetailScreen() {
  const { certificateId } = useParams<{ certificateId: string }>();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Certificate</h1>
      {isUuid(certificateId) ? (
        <Detail certificateId={certificateId} />
      ) : (
        <p role="alert" className="mt-4 text-sm" data-testid="not-found">
          No certificate has this id.
        </p>
      )}
    </>
  );
}
