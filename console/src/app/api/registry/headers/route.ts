// The Auditor screen's ledger rows (SPEC 7 scene 9; SPEC_DECISIONS 24, 112): the hash chain headers
// around one seq, read with `view=headers` only, so no payload is ever returned. It is the single
// registry route without the operator session gate (decision 20): headers are open to every member
// (`registry.yaml` `paths./v1/ledger/events.get`), and the route takes no cookie and no bank token.
import { readLedgerHeaders } from "@/lib/api/registry-server";
import { errorResponse, fromRegistry } from "@/lib/operator/responses";

export const dynamic = "force-dynamic";

const SEQ = /^[1-9][0-9]{0,15}$/;

export async function GET(request: Request): Promise<Response> {
  const text = new URL(request.url).searchParams.get("seq") ?? "";
  const seq = SEQ.test(text) ? Number(text) : NaN;
  if (!Number.isSafeInteger(seq)) {
    return errorResponse(422, "VALIDATION_ERROR", "seq must be a whole number from 1.");
  }
  return fromRegistry(await readLedgerHeaders(seq));
}
