// One step of a loan's lineage, drawn as a timeline (design Ledger v4, Lineage): the tape it came
// from, the cleaning issues, the four local checks with their evidence, and the registry request
// (or none) (SPEC_DECISIONS 95). Only readable fields are shown: no idempotency key, no hash and no
// raw row.
import Link from "next/link";
import type { ReactNode } from "react";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";

import { CheckEvidence } from "./check-evidence";
import { RegistryRequest } from "./registry-request";
import type { LoanLineage } from "./use-loans";

type Step = LoanLineage["steps"][number];

function Node({ title, children }: { title: string; children: ReactNode }) {
  return (
    <li className="relative pb-7 pl-12 last:pb-0">
      <span
        aria-hidden="true"
        className="absolute top-[3px] left-[7px] size-[18px] rounded-full border-2 border-[#aba598] bg-surface"
      />
      <h3 className="mb-2 text-base leading-6 font-semibold">{title}</h3>
      {children}
    </li>
  );
}

function Checks({ checks }: { checks: Step["checks"] }) {
  if (checks.length === 0) return <p className="text-[15px] text-ink-2">none</p>;
  return (
    <ul className="grid gap-3 lg:grid-cols-2">
      {checks.map((c) => (
        <li key={c.check_id} data-testid="lineage-check" className="op-card !p-5">
          <p className="flex flex-wrap items-center gap-3 border-b border-line pb-4">
            <StatusPill value={c.result} testId="check-result" />
            <span className="font-mono text-sm font-semibold" data-testid="check-type">
              {c.check_type}
            </span>
            <span className="ml-auto font-mono text-[13px] text-ink-2" data-testid="check-reason">
              {c.reason_code}
            </span>
          </p>
          <CheckEvidence evidence={c.evidence} label={`Evidence for ${c.check_type}`} />
        </li>
      ))}
    </ul>
  );
}

export function LineageStep({ step }: { step: Step }) {
  return (
    <section aria-label={`Tape ${step.file_name}`} data-testid="lineage-step">
      <ol className="relative before:absolute before:top-2 before:bottom-2 before:left-[15px] before:w-0.5 before:bg-line">
        <Node title="Tape">
          <p className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[15px] text-ink-2">
            <span data-testid="step-tape">
              <Link href={`/tapes/${step.submission_id}/items`} className="op-link font-mono">
                {step.file_name}
              </Link>
            </span>
            <span data-testid="step-kind" className="inline-flex items-center gap-4">
              <Tag value={step.kind} />
              <span className="sr-only">, </span>
              <span>
                As of <span className="font-mono text-ink">{step.as_of_date}</span>
              </span>
            </span>
            <span data-testid="step-disposition">
              <Tag value={step.disposition} />
            </span>
            <span className="inline-flex items-center gap-2">
              Certificate
              <span className="font-mono text-ink" data-testid="step-certificate">
                {step.certificate ? (
                  <Link
                    href={`/certificates/${step.certificate.certificate_id}`}
                    className="op-link"
                  >
                    {step.certificate.certificate_id}
                  </Link>
                ) : (
                  "none"
                )}
              </span>
            </span>
          </p>
        </Node>
        <Node title="Cleaning">
          {step.cleaning_issues.length === 0 ? (
            <p className="text-[15px] text-ink-2" data-testid="step-issues">
              none
            </p>
          ) : (
            <ul className="font-mono text-sm leading-6" data-testid="step-issues">
              {step.cleaning_issues.map((i) => (
                <li key={i.issue_id}>
                  {i.field}: {i.problem} ({i.action})
                </li>
              ))}
            </ul>
          )}
        </Node>
        <Node title="Local checks">
          <Checks checks={step.checks} />
        </Node>
        <Node title="Registry request">
          <RegistryRequest request={step.registry_request} />
        </Node>
      </ol>
    </section>
  );
}
