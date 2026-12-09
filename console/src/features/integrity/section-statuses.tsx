// The status of each other section of the bank's integrity report (SPEC_DECISIONS 113), as the bank
// reported it, in a card of name and pill rows. The console judges nothing.
import { StatusPill } from "@/components/status/status-pill";

import type { IntegrityReport } from "./use-integrity";

const SECTIONS: readonly (keyof IntegrityReport)[] = [
  "certificates",
  "audit_log",
  "raw_data",
  "database_controls",
  "registry_messages",
  "evidence",
];

export function SectionStatuses({ report }: { report: IntegrityReport }) {
  const shown = SECTIONS.flatMap((field) => {
    const section = report[field];
    return section && typeof section === "object" && "status" in section
      ? [{ field, status: String(section.status) }]
      : [];
  });
  return (
    <section aria-labelledby="sections-heading">
      <h2 id="sections-heading" className="mb-4 text-xl leading-7 font-semibold">
        Other checks
      </h2>
      <dl className="grid gap-x-7 rounded-xl border border-line bg-surface px-5 py-1.5 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map(({ field, status }) => (
          <div
            key={field}
            className="flex items-center justify-between gap-3 border-b border-line py-3"
          >
            <dt className="font-mono text-sm">{field}</dt>
            <dd>
              <StatusPill value={status} testId={`section-${field}`} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
