"use client";

// True once a tape the page first saw still moving is reported COMPLETED, so the page can count its
// numbers up and say so in a toast, once (design Ledger v4). Display only: the status is the bank's.
import { useEffect, useState } from "react";

import { showToast } from "@/components/feedback/toast";

import type { Tape } from "./use-tapes";

export function useCompletedOnScreen(tape: Tape | undefined): boolean {
  const [firstStatus, setFirstStatus] = useState<Tape["status"] | null>(null);
  if (tape && firstStatus === null) setFirstStatus(tape.status);
  const completed =
    firstStatus !== null && firstStatus !== "COMPLETED" && tape?.status === "COMPLETED";
  const locked = tape?.counts.items_locked;
  useEffect(() => {
    if (completed) showToast(`Tape completed · ${locked} locked`);
    // Once per completion: the locked count is final when the tape completes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [completed]);
  return completed;
}
