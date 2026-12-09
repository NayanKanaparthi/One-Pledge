"use client";

// The facilities feature's data hook (SPEC 7 scene 1; SPEC_DECISIONS 84): GET /v1/facilities on the
// tab's bank, a page at a time.
import { useBankSession } from "@/features/auth/session-provider";
import type { components } from "@/generated/bank_agent";
import { usePagedList, type PagedList } from "@/lib/use-paged-list";

export type Facility = components["schemas"]["Facility"];

/** The contract's largest page, used where the whole list is needed at once (the upload form). */
export const MAX_PAGE = 200;

export function useFacilities(limit = 50): PagedList<Facility> {
  const { client } = useBankSession();
  return usePagedList<Facility>(
    (offset) => client.GET("/v1/facilities", { params: { query: { limit, offset } } }),
    `facilities#${limit}`,
  );
}
