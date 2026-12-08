"use client";

// Which rows of a list arrived with the latest refresh (a registry sync), so they carry the warm
// highlight once (design Ledger v4: new alert rows). The first list shown and a page change mark
// nothing; only ids first seen after `round` changed are marked. Display only.
import { useState } from "react";

interface Seen {
  key: string;
  round: number;
  ids: ReadonlySet<string>;
  fresh: ReadonlySet<string>;
}

export function useFreshRows(ids: readonly string[] | undefined, round: number) {
  const [seen, setSeen] = useState<Seen | null>(null);
  const key = ids ? ids.join(",") : "";
  if (ids && (seen?.key !== key || seen.round !== round)) {
    const refreshed = seen !== null && seen.round !== round;
    setSeen({
      key,
      round,
      ids: new Set([...(seen?.ids ?? []), ...ids]),
      fresh: refreshed ? new Set(ids.filter((id) => !seen.ids.has(id))) : new Set(),
    });
  }
  return (id: string) => seen?.fresh.has(id) ?? false;
}
