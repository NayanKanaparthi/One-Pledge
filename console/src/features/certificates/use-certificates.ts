"use client";

// The certificates feature's data hook (SPEC 7 scene 1; SPEC_DECISIONS 84): GET /v1/certificates on
// the tab's bank, for every submission or for one.
import { useBankSession } from "@/features/auth/session-provider";
import type { components } from "@/generated/bank_agent";
import { useLoaded, type Loaded, type OneAnswer } from "@/lib/use-loaded";
import { usePagedList, type PagedList } from "@/lib/use-paged-list";

export type Certificate = components["schemas"]["Certificate"];
export type CertificateDetail = components["schemas"]["CertificateDetail"];

/** The contract's largest page; reading every certificate takes the fewest calls (decision 87). */
const PAGE_LIMIT = 200;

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

/**
 * Every certificate of one submission, read page after page until `total` is reached or a page is
 * empty (SPEC_DECISIONS 87). A failed page gives its error and no certificates, so no partial sum
 * can be shown.
 */
export function useSubmissionCertificates(submissionId: string): Loaded<Certificate[]> {
  const { client } = useBankSession();
  return useLoaded<Certificate[]>(async (): Promise<OneAnswer<Certificate[]>> => {
    const all: Certificate[] = [];
    for (;;) {
      const { data, error } = await client.GET("/v1/certificates", {
        params: {
          query: { submission_id: submissionId, limit: PAGE_LIMIT, offset: all.length },
        },
      });
      if (!data) return { error };
      all.push(...data.items);
      if (data.items.length === 0 || all.length >= data.total) return { data: all };
    }
  }, `submission-certificates#${submissionId}`);
}

/** One certificate with its signed body and signature, as the bank returned it (decision 88). */
export function useCertificateDetail(certificateId: string): Loaded<CertificateDetail> {
  const { client } = useBankSession();
  return useLoaded<CertificateDetail>(
    () =>
      client.GET("/v1/certificates/{certificate_id}", {
        params: { path: { certificate_id: certificateId } },
      }),
    `certificate#${certificateId}`,
  );
}
