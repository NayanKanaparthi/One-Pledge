"use client";

// The certificates feature's data hook (SPEC 7 scene 1; SPEC_DECISIONS 84): GET /v1/certificates on
// the tab's bank, for every submission or for one.
import { useBankSession } from "@/features/auth/session-provider";
import type { components } from "@/generated/bank_agent";
import { usePagedList, type PagedList } from "@/lib/use-paged-list";

export type Certificate = components["schemas"]["Certificate"];

/** Certificates the bank holds, newest first as the bank orders them; only `submissionId`'s if given. */
export function useCertificates(submissionId?: string): PagedList<Certificate> {
  const { client } = useBankSession();
  return usePagedList<Certificate>(
    (offset) =>
      client.GET("/v1/certificates", {
        params: { query: { offset, ...(submissionId ? { submission_id: submissionId } : {}) } },
      }),
    `certificates#${submissionId ?? "all"}`,
  );
}
