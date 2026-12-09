// The registry request of one lineage step, or the sentence that none was sent (SPEC_DECISIONS 23,
// 95). Fields as the bank returned them; the registry result is a tag.
import type { ReactNode } from "react";

import { Tag } from "@/components/status/tag";

import type { LoanLineage } from "./use-loans";

type Request = LoanLineage["steps"][number]["registry_request"];

function Row({ label, id, children }: { label: string; id: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[13px] leading-[18px] text-ink-2">{label}</dt>
      <dd className="mt-1 font-mono text-sm break-all" data-testid={id}>
        {children}
      </dd>
    </div>
  );
}

export function RegistryRequest({ request }: { request: Request }) {
  if (request === null) {
    return (
      <p className="text-[15px] text-ink-2" data-testid="registry-request-none">
        Registry request: none. Nothing about this loan was sent to the registry.
      </p>
    );
  }
  const { outcome } = request;
  return (
    <dl
      className="grid gap-x-6 gap-y-3 rounded-xl border border-line bg-surface p-5 sm:grid-cols-3"
      data-testid="registry-request"
    >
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
        {outcome.result ? <Tag value={outcome.result} /> : "no answer yet"}
      </Row>
    </dl>
  );
}
