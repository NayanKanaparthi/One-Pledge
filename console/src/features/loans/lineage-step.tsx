// One step of a loan's lineage: the tape it came from, the cleaning issues, the four local checks
// with their evidence, the registry request (or none) and the certificate (SPEC_DECISIONS 95). Only
// readable fields are shown: no idempotency key, no hash and no raw row.
import Link from "next/link";

import type { LoanLineage } from "./use-loans";

type Step = LoanLineage["steps"][number];

function Row({ label, id, children }: { label: string; id: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-mono text-xs break-all" data-testid={id}>
        {children}
      </dd>
    </div>
  );
}

function RegistryRequest({ request }: { request: Step["registry_request"] }) {
  if (request === null) {
    return (
      <p className="text-sm" data-testid="registry-request-none">
        Registry request: none. Nothing about this loan was sent to the registry.
      </p>
    );
  }
  const { outcome } = request;
  return (
    <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2" data-testid="registry-request">
      <Row label="Registry request" id="request-id">
        {request.request_id}
      </Row>
      <Row label="Kind and origin" id="request-kind">
        {request.kind}, {request.origin}
      </Row>
      <Row label="Attempts" id="request-attempts">
        {request.attempts}
      </Row>
      <Row label="Sent at" id="request-sent">
        {request.sent_at ?? "not sent"}
      </Row>
      <Row label="Response status" id="request-status">
        {request.response_status ?? "none"}
      </Row>
      <Row label="Registry result" id="request-result">
        {outcome.result ?? "no answer yet"}
      </Row>
    </dl>
  );
}

export function LineageStep({ step }: { step: Step }) {
  return (
    <section
      aria-label={`Tape ${step.file_name}`}
      className="mt-4 rounded-md border border-border p-4"
      data-testid="lineage-step"
    >
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        <Row label="Tape" id="step-tape">
          <Link href={`/tapes/${step.submission_id}/items`} className="underline">
            {step.file_name}
          </Link>
        </Row>
        <Row label="Kind and as-of date" id="step-kind">
          {step.kind}, {step.as_of_date}
        </Row>
        <Row label="Disposition" id="step-disposition">
          {step.disposition}
        </Row>
        <Row label="Certificate" id="step-certificate">
          {step.certificate ? (
            <Link href={`/certificates/${step.certificate.certificate_id}`} className="underline">
              {step.certificate.certificate_id}
            </Link>
          ) : (
            "none"
          )}
        </Row>
      </dl>
      <h3 className="mt-4 mb-1 text-sm font-semibold">Cleaning issues</h3>
      {step.cleaning_issues.length === 0 ? (
        <p className="text-sm" data-testid="step-issues">
          none
        </p>
      ) : (
        <ul className="font-mono text-xs" data-testid="step-issues">
          {step.cleaning_issues.map((i) => (
            <li key={i.issue_id}>
              {i.field}: {i.problem} ({i.action})
            </li>
          ))}
        </ul>
      )}
      <h3 className="mt-4 mb-1 text-sm font-semibold">Local checks</h3>
      {step.checks.length === 0 ? (
        <p className="text-sm">none</p>
      ) : (
        <ul className="space-y-3">
          {step.checks.map((c) => (
            <li key={c.check_id} data-testid="lineage-check">
              <p className="font-mono text-xs">
                <span data-testid="check-type">{c.check_type}</span>:{" "}
                <span data-testid="check-result">{c.result}</span> (
                <span data-testid="check-reason">{c.reason_code}</span>)
              </p>
              <pre
                tabIndex={0}
                aria-label={`Evidence for ${c.check_type}`}
                className="mt-1 max-h-48 overflow-auto rounded-md border border-border p-2 text-xs"
                data-testid="check-evidence"
              >
                {JSON.stringify(c.evidence, null, 2)}
              </pre>
            </li>
          ))}
        </ul>
      )}
      <h3 className="mt-4 mb-1 text-sm font-semibold">Registry</h3>
      <RegistryRequest request={step.registry_request} />
    </section>
  );
}
