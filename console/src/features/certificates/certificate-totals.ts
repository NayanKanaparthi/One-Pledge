// The one calculation of the console (SPEC_DECISIONS 87): the certificate summaries of a submission
// added field by field, and the written-out mapping from each summary field to the tape count it
// is read against. It is arithmetic on integers the bank returned; it judges nothing.
import type { components } from "@/generated/bank_agent";

export type CertificateSummary = components["schemas"]["CertificateSummary"];
export type TapeCountsShape = components["schemas"]["TapeCounts"];

/**
 * `CertificateSummary` field to `TapeCounts` field: `SUMMARY_COUNTS` of
 * `evaluation/.../demo/scenes_onboarding.py` (SPEC_DECISIONS 38). In this order on screen.
 */
export const SUMMARY_TO_TAPE_COUNT = {
  checked: "items_submitted",
  locked: "items_locked",
  held: "items_conflict",
  released: "items_released",
  rejected: "items_rejected",
} as const satisfies Record<keyof CertificateSummary, keyof TapeCountsShape>;

export type SummaryField = keyof typeof SUMMARY_TO_TAPE_COUNT;

export const SUMMARY_FIELDS = Object.keys(SUMMARY_TO_TAPE_COUNT) as SummaryField[];

/** Each summary field added over `certificates`, all of the submission's, not one page. */
export function sumSummaries(
  certificates: readonly { summary: CertificateSummary }[],
): CertificateSummary {
  const total: CertificateSummary = { checked: 0, locked: 0, held: 0, released: 0, rejected: 0 };
  for (const { summary } of certificates)
    for (const field of SUMMARY_FIELDS) total[field] += summary[field];
  return total;
}
