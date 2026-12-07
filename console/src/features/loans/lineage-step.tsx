// One step of a loan's lineage: the tape it came from, the cleaning issues, the four local checks
// with their evidence, the registry request (or none) and the certificate (SPEC_DECISIONS 95). Only
// readable fields are shown: no idempotency key, no hash and no raw row.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";

import { CheckEvidence } from "./check-evidence";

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
        {outcome.result ? <StatusPill value={outcome.result} /> : "no answer yet"}
      </Row>
    </dl>
  );
}

export function LineageStep({ step }: { step: Step }) {
  return (
    <section
      aria-label={`Tape ${step.file_name}`}
      className="relative mt-4 border-l-2 border-border pb-2 pl-6"
      data-testid="lineage-step"
    >
      <span
        aria-hidden="true"
        className="absolute top-1 -left-[7px] size-3 rounded-full border-2 border-ink bg-surface"
      />
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        <Row label="Tape" id="step-tape">
          <Link href={`/tapes/${step.submission_id}/items`} className="whitespace-nowrap underline">
            {step.file_name}
          </Link>
        </Row>
        <Row label="Kind and as-of date" id="step-kind">
          {step.kind}, {step.as_of_date}
        </Row>
        <Row label="Disposition" id="step-disposition">
          <Tag value={step.disposition} />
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
      <h3 className="mt-5 mb-1 text-sm font-semibold">Cleaning issues</h3>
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
      <h3 className="mt-5 mb-2 text-sm font-semibold">Local checks</h3>
      {step.checks.length === 0 ? (
        <p className="text-sm">none</p>
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {step.checks.map((c) => (
            <li key={c.check_id} data-testid="lineage-check" className="op-card !p-3">
              <p className="flex flex-wrap items-center gap-2 text-xs">
                <StatusPill value={c.result} testId="check-result" />
                <span className="font-mono font-medium" data-testid="check-type">
                  {c.check_type}
                </span>
                <span className="font-mono text-muted-foreground" data-testid="check-reason">
                  {c.reason_code}
                </span>
              </p>
              <CheckEvidence evidence={c.evidence} label={`Evidence for ${c.check_type}`} />
            </li>
          ))}
        </ul>
      )}
      <h3 className="mt-5 mb-1 text-sm font-semibold">Registry</h3>
      <RegistryRequest request={step.registry_request} />
    </section>
  );
}
