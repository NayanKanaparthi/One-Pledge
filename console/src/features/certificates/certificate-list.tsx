// The signed certificates the bank received from the registry, each field as the bank returned it
// (SPEC 7 scene 1: "A signed certificate appears"). The bank checked the signature; the console
// shows its `verified` answer and never checks anything itself. Each id opens the detail.
import Link from "next/link";

import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";
import type { Column } from "@/components/table/data-table";
import type { ListState } from "@/components/table/list-state";
import { ListView } from "@/components/table/list-view";
import { MonoValue } from "@/components/value/mono-value";

import type { Certificate } from "./use-certificates";

const SUMMARY = ["checked", "locked", "held", "released", "rejected"] as const;

const COLUMNS: readonly Column<Certificate>[] = [
  {
    id: "id",
    header: "Certificate",
    cell: (c) => (
      <Link
        href={`/certificates/${c.certificate_id}`}
        className="font-mono text-xs whitespace-nowrap underline"
        data-testid="certificate-id"
      >
        {c.certificate_id}
      </Link>
    ),
  },
  { id: "kind", header: "Kind", cell: (c) => <Tag value={c.kind} /> },
  { id: "seq", header: "As of seq", align: "right", cell: (c) => c.as_of_seq },
  {
    id: "issued",
    header: "Issued at",
    cell: (c) => <span className="font-mono text-xs whitespace-nowrap">{c.issued_at}</span>,
  },
  ...SUMMARY.map((field): Column<Certificate> => ({
    id: field,
    header: field[0]!.toUpperCase() + field.slice(1),
    align: "right",
    cell: (c) => <span data-testid={`summary-${field}`}>{c.summary[field]}</span>,
  })),
  {
    id: "key",
    header: "Signing key",
    cell: (c) => <span className="font-mono text-xs whitespace-nowrap">{c.signing_key_id}</span>,
  },
  {
    id: "verified",
    header: "Verified by the bank",
    cell: (c) => (
      <span
        data-testid="certificate-verified"
        className="inline-flex items-center whitespace-nowrap"
      >
        <StatusPill value={c.verified ? "Yes" : "No"} tone={c.verified ? "good" : "problem"} />
        <span className="sr-only">, </span>
        <span className="ml-2 font-mono text-xs text-muted-foreground">{c.verified_at}</span>
        {c.failure_reason ? (
          <>
            <span className="sr-only">, </span>
            <span className="ml-2 font-mono text-xs">{c.failure_reason}</span>
          </>
        ) : null}
      </span>
    ),
  },
  {
    id: "hash",
    header: "Body hash",
    cell: (c) => <MonoValue value={c.body_hash} label="body hash" truncate />,
  },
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
