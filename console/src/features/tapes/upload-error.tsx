// An upload the bank refused (SPEC_DECISIONS 80): the contract code, message and request id; for a
// duplicate, a link to the earlier submission the bank named; for a file over the limit, the limits
// as bank_agent.yaml states them. The console checks neither itself.
import Link from "next/link";

import { ErrorState } from "@/components/state/error-state";
import { isUuid } from "@/lib/format";

import type { BankError } from "./use-tapes";

/** `POST /v1/tapes` limits, quoted from bank_agent.yaml. */
export const TAPE_LIMITS = "5 MiB, 20,000 data rows, 64 columns, 512 characters per cell";

export function UploadError({ error }: { error?: BankError }) {
  const earlier =
    error?.code === "TAPE_DUPLICATE"
      ? error.details?.find((detail) => detail.field === "submission_id")?.issue
      : undefined;
  return (
    <div className="mt-4 space-y-2" data-testid="upload-error">
      <ErrorState error={error} />
      {isUuid(earlier) ? (
        <p className="text-sm">
          <Link href={`/tapes/${earlier}`} className="underline" data-testid="duplicate-link">
            Open the earlier submission
          </Link>
        </p>
      ) : null}
      {error?.code === "TAPE_TOO_LARGE" ? (
        <p className="text-sm" data-testid="tape-limits">
          The bank accepts a tape of at most {TAPE_LIMITS}.
        </p>
      ) : null}
    </div>
  );
}
