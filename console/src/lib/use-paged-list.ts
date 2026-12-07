"use client";

// Turns a page fetcher into the ListState a ListView shows (SPEC 6.3; SPEC_DECISIONS 66, 84). The
// fetcher calls the typed client; this hook only tracks which page is shown and its answer.
import { useEffect, useEffectEvent, useState } from "react";

import type { ContractError, ListPage, ListState } from "@/components/table/list-state";

/** What a typed client call answered: a page, or the contract error body. */
export interface PageAnswer<Row> {
  data?: ListPage<Row>;
  error?: { error: ContractError };
}

export type PageFetcher<Row> = (offset: number) => Promise<PageAnswer<Row>>;

export interface PagedList<Row> {
  state: ListState<Row>;
  setOffset: (offset: number) => void;
}

/**
 * Fetches the page at the current offset whenever `key` or the offset changes. A new `key` (for
 * example another filter) starts again at offset 0. A thrown fetch is shown as "did not answer".
 */
export function usePagedList<Row>(fetchPage: PageFetcher<Row>, key: string): PagedList<Row> {
  const [position, setPosition] = useState({ key, offset: 0 });
  const offset = position.key === key ? position.offset : 0;
  const tag = `${key}#${offset}`;
  const [answer, setAnswer] = useState<{ tag: string; state: ListState<Row> } | null>(null);
  const load = useEffectEvent((at: number) => fetchPage(at));

  useEffect(() => {
    let active = true;
    load(offset).then(
      ({ data, error }) => {
        if (!active) return;
        const state: ListState<Row> = data
          ? { status: "ready", page: data }
          : { status: "error", error: error?.error };
        setAnswer({ tag, state });
      },
      () => active && setAnswer({ tag, state: { status: "error" } }),
    );
    return () => {
      active = false;
    };
  }, [tag, offset]);

  return {
    state: answer?.tag === tag ? answer.state : { status: "loading" },
    setOffset: (next) => setPosition({ key, offset: next }),
  };
}
