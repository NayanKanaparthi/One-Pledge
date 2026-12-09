// The signed certificates the bank received from the registry, each field as the bank returned it
// (SPEC 7 scene 1: "A signed certificate appears"). The bank checked the signature; the console
// shows its `verified` answer and never checks anything itself. Each id opens the detail.
import Link from "next/link";

import { Tag } from "@/components/status/tag";
import type { Column } from "@/components/table/data-table";
import type { ListState } from "@/components/table/list-state";
import { ListView } from "@/components/table/list-view";
import { formatTime } from "@/lib/format";

import type { Certificate } from "./use-certificates";
import { VerifiedPill } from "./verified-pill";

const SUMMARY = ["checked", "locked", "held", "released", "rejected"] as const;

const COLUMNS: readonly Column<Certificate>[] = [
  {
    id: "id",
    header: "Certificate",
    cell: (c) => (
      <Link
        href={`/certificates/${c.certificate_id}`}
        className="op-link font-mono"
        data-testid="certificate-id"
        title={c.certificate_id}
      >
        <span aria-hidden="true">
          {c.certificate_id.slice(0, 8)}…{c.certificate_id.slice(-9)}
        </span>
        <span className="sr-only">{c.certificate_id}</span>
      </Link>
    ),
  },
  { id: "verified", header: "Verified", cell: (c) => <VerifiedPill certificate={c} /> },
  { id: "kind", header: "Kind", cell: (c) => <Tag value={c.kind} /> },
  {
    id: "seq",
    header: "As of seq",
    align: "right",
    cell: (c) => <span className="font-mono">{c.as_of_seq}</span>,
  },
  {
    id: "issued",
    header: "Issued",
    cell: (c) => <span className="font-mono">{formatTime(c.issued_at)}</span>,
  },
  {
    id: "key",
    header: "Signing key",
    cell: (c) => <span className="font-mono text-sm text-ink-2">{c.signing_key_id}</span>,
  },
  ...SUMMARY.map((field): Column<Certificate> => ({
    id: field,
    header: field[0]!.toUpperCase() + field.slice(1),
    align: "right",
    cell: (c) => <span data-testid={`summary-${field}`}>{c.summary[field]}</span>,
  })),
];

export interface CertificateListProps {
  state: ListState<Certificate>;
  onOffsetChange: (offset: number) => void;
  emptyMessage: string;
}

export function CertificateList({ state, onOffsetChange, emptyMessage }: CertificateListProps) {
  return (
    <ListView
      state={state}
      caption="Certificates"
      columns={COLUMNS}
      rowKey={(c) => c.certificate_id}
      emptyMessage={emptyMessage}
      onOffsetChange={onOffsetChange}
    />
  );
}
