// The status of each other section of the bank's integrity report (SPEC_DECISIONS 113), as the bank
// reported it. The console judges nothing.
import { StatusPill } from "@/components/status/status-pill";

import type { IntegrityReport } from "./use-integrity";

const SECTIONS: readonly { field: keyof IntegrityReport; label: string }[] = [
  { field: "certificates", label: "Certificates" },
  { field: "audit_log", label: "Audit log" },
  { field: "raw_data", label: "Raw data" },
  { field: "database_controls", label: "Database controls" },
  { field: "registry_messages", label: "Registry messages" },
  { field: "evidence", label: "Evidence" },
];

export function SectionStatuses({ report }: { report: IntegrityReport }) {
  const shown = SECTIONS.flatMap(({ field, label }) => {
    const section = report[field];
    return section && typeof section === "object" && "status" in section
      ? [{ field, label, status: section.status }]
      : [];
  });
  return (
    <section aria-labelledby="sections-heading" className="mt-8">
      <h2 id="sections-heading" className="mb-2 text-lg font-semibold">
        The bank&apos;s other checks
      </h2>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        {shown.map(({ field, label, status }) => (
          <div key={field}>
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="mt-1">
              <StatusPill value={status} testId={`section-${field}`} />
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
