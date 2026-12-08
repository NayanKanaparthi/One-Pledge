// The bank's answer on a certificate's signature as one pill: VERIFIED when the bank's `verified` is
// true, NOT_VERIFIED otherwise (SPEC_DECISIONS 149). The bank checked; the console only words it.
// The test id element reads "VERIFIED, <verified_at>" and, for a failure, ", <failure_reason>".
import { StatusPill } from "@/components/status/status-pill";

import type { Certificate } from "./use-certificates";

export function verifiedWord(certificate: Pick<Certificate, "verified">): string {
  return certificate.verified ? "VERIFIED" : "NOT_VERIFIED";
}

export function VerifiedPill({
  certificate,
  showTime = false,
}: {
  certificate: Pick<Certificate, "verified" | "verified_at" | "failure_reason">;
  /** Shows the verified time beside the pill; otherwise only screen readers hear it. */
  showTime?: boolean;
}) {
  return (
    <span data-testid="certificate-verified" className="inline-flex items-center gap-2">
      <StatusPill
        value={verifiedWord(certificate)}
        tone={certificate.verified ? "good" : "problem"}
      />
      <span className="sr-only">, </span>
      <span className={showTime ? "font-mono text-sm" : "sr-only"}>{certificate.verified_at}</span>
      {certificate.failure_reason ? (
        <>
          <span className="sr-only">, </span>
          <span className="font-mono text-[13px]">{certificate.failure_reason}</span>
        </>
      ) : null}
    </span>
  );
}
