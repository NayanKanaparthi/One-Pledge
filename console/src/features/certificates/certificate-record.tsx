// The fixed record of one certificate (design Ledger v4, Certificate): identity, batch, signing and
// the counts in the signed body, in the same order on every certificate, each value as the bank
// returned it, ids and hashes in mono with copy.
import type { ReactNode } from "react";

import { CountGrid } from "@/components/status/count-grid";
import { MonoValue } from "@/components/value/mono-value";

import type { Certificate } from "./use-certificates";

type Key = keyof Certificate;

const GROUPS: readonly { title: string; fields: readonly { key: Key; label: string }[] }[] = [
  {
    title: "Identity",
    fields: [
      { key: "certificate_id", label: "Certificate id" },
      { key: "submission_id", label: "Submission id" },
      { key: "registry_submission_id", label: "Registry submission id" },
      { key: "request_id", label: "Request id" },
    ],
  },
  {
    title: "Batch",
    fields: [
      { key: "kind", label: "Kind" },
      { key: "as_of_seq", label: "As of seq" },
      { key: "issued_at", label: "Issued at" },
      { key: "received_at", label: "Received at" },
    ],
  },
  {
    title: "Signing",
    fields: [
      { key: "signing_key_id", label: "Signing key id" },
      { key: "body_hash", label: "Body hash" },
    ],
  },
];

const SUMMARY = ["checked", "locked", "held", "released", "rejected"] as const;

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="op-card">
      <h2 className="pb-4 text-base leading-6 font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function CertificateRecord({ certificate }: { certificate: Certificate }) {
  return (
    <div className="flex flex-col gap-5" data-testid="certificate-fields">
      {GROUPS.map((group) => (
        <Card key={group.title} title={group.title}>
          <dl>
            {group.fields.map(({ key, label }) => (
              <div
                key={key}
                className="grid gap-1 border-t border-line py-3.5 sm:grid-cols-[13.5rem_minmax(0,1fr)]"
              >
                <dt className="text-sm text-ink-2">{label}</dt>
                <dd className="min-w-0">
                  <MonoValue
                    value={String(certificate[key])}
                    label={label.toLowerCase()}
                    testId={`field-${key}`}
                  />
                </dd>
              </div>
            ))}
          </dl>
        </Card>
      ))}
      <Card title="Counts in the signed body">
        <CountGrid
          lead
          bare
          columns="grid-cols-2 sm:grid-cols-5"
          items={SUMMARY.map((field) => ({
            key: field,
            label: field[0]!.toUpperCase() + field.slice(1),
            value: certificate.summary[field],
            testId: `body-summary-${field}`,
          }))}
        />
      </Card>
    </div>
  );
}
