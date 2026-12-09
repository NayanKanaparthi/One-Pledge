// The certificate counts beside the tape counts (SPEC_DECISIONS 87; RUBRIC SC-02). Each row reads
// one certificate summary field, summed over all the submission's certificates, against the tape
// count it maps to. Both numbers are shown as they are; the console says nothing about whether
// they agree.
import { EmptyState } from "@/components/state/empty-state";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { DataTable, type Column } from "@/components/table/data-table";
import {
  SUMMARY_FIELDS,
  SUMMARY_TO_TAPE_COUNT,
  sumSummaries,
  type CertificateSummary,
  type SummaryField,
} from "@/features/certificates/certificate-totals";
import type { Certificate } from "@/features/certificates/use-certificates";
import type { Loaded } from "@/lib/use-loaded";

import type { Tape } from "./use-tapes";

export interface CertificateComparisonProps {
  counts: Tape["counts"];
  certificates: Loaded<Certificate[]>;
}

function columns(sum: CertificateSummary, counts: Tape["counts"]): Column<SummaryField>[] {
  return [
    {
      id: "summary",
      header: "Certificate field",
      cell: (field) => <span className="font-mono">{field}</span>,
    },
    {
      id: "sum",
      header: "Summed over the certificates",
      align: "right",
      cell: (field) => <span data-testid={`sum-${field}`}>{sum[field]}</span>,
    },
    {
      id: "count",
      header: "Tape count field",
      cell: (field) => <span className="font-mono">{SUMMARY_TO_TAPE_COUNT[field]}</span>,
    },
    {
      id: "value",
      header: "Tape count",
      align: "right",
      cell: (field) => (
        <span data-testid={`tape-${SUMMARY_TO_TAPE_COUNT[field]}`}>
          {counts[SUMMARY_TO_TAPE_COUNT[field]]}
        </span>
      ),
    },
  ];
}

export function CertificateComparison({ counts, certificates }: CertificateComparisonProps) {
  if (certificates.status === "loading") return <LoadingState what="the certificates" />;
  if (certificates.status === "error") return <ErrorState error={certificates.error} />;
  const list = certificates.data;
  if (list.length === 0)
    return <EmptyState message="The bank holds no certificate for this tape yet." />;
  return (
    <div>
      <p className="mb-3 text-sm text-ink-2" data-testid="certificates-summed">
        Summed over {list.length} {list.length === 1 ? "certificate" : "certificates"}.
      </p>
      <DataTable
        caption="Certificate counts against tape counts"
        columns={columns(sumSummaries(list), counts)}
        rows={SUMMARY_FIELDS}
        rowKey={(field) => field}
      />
    </div>
  );
}
