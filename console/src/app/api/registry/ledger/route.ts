// The operator's ledger (SPEC 8.1; SPEC_DECISIONS 3, 20, 29, 105): every event with its codes-only
// payload (`view=full`) up to the head seq, read with the auditor key on this server. A request
// without the operator session gets 401 and the registry is not called.
import { readFullLedger } from "@/lib/api/registry-server";
import { fromRegistry, requireOperator } from "@/lib/operator/responses";

export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<Response> {
  const refused = requireOperator(request);
  if (refused) return refused;
  return fromRegistry(await readFullLedger());
}
