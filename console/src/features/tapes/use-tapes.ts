"use client";

// The tapes feature's data hooks (SPEC 7 scene 1; SPEC_DECISIONS 79 to 84): the tape list, the
// upload, the progress poll and the retry, all on the tab's bank through the typed client.
import { useEffect, useState } from "react";

import type { ContractError, ListState } from "@/components/table/list-state";
import type { TapeKind } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";
import type { Certificate } from "@/features/certificates/use-certificates";
import type { components } from "@/generated/bank_agent";
import { useLoaded, type Loaded } from "@/lib/use-loaded";
import { usePagedList, type PagedList } from "@/lib/use-paged-list";

export type Tape = components["schemas"]["TapeSubmission"];
export type TapeItem = components["schemas"]["TapeItem"];
export type BankError = components["schemas"]["ErrorResponse"]["error"];

/** An action's outcome: idle, in flight, or failed; `error` absent means the bank did not answer. */
export type ActionState =
  { status: "idle" | "submitting" } | { status: "error"; error?: BankError };

/** The statuses after which the bank does no more work on a tape (WP6 edge case; decision 81). */
const END_STATUSES: readonly Tape["status"][] = ["COMPLETED", "FAILED"];
export const POLL_MS = 1000;

export function useTapeList(): PagedList<Tape> {
  const { client } = useBankSession();
  return usePagedList<Tape>(
    (offset) => client.GET("/v1/tapes", { params: { query: { offset } } }),
    "tapes",
  );
}

/** One tape as the bank returned it, read once (the items screen header; decision 86). */
export function useTape(submissionId: string): Loaded<Tape> {
  const { client } = useBankSession();
  return useLoaded<Tape>(
    () =>
      client.GET("/v1/tapes/{submission_id}", {
        params: { path: { submission_id: submissionId } },
      }),
    `tape#${submissionId}`,
  );
}

/** The rows of one tape in the bank's order, paged at the bank's default size (decision 86). */
export function useTapeItems(submissionId: string): PagedList<TapeItem> {
  const { client } = useBankSession();
  return usePagedList<TapeItem>(
    (offset) =>
      client.GET("/v1/tapes/{submission_id}/items", {
        params: { path: { submission_id: submissionId }, query: { offset } },
      }),
    `tape-items#${submissionId}`,
  );
}

export interface UploadInput {
  facilityId: string;
  kind: TapeKind;
  asOfDate: string;
  file: File;
}

/** POST /v1/tapes as multipart; resolves to the new submission id on 202 (decision 79). */
export function useTapeUpload() {
  const { client } = useBankSession();
  const [state, setState] = useState<ActionState>({ status: "idle" });

  async function upload({ facilityId, kind, asOfDate, file }: UploadInput) {
    setState({ status: "submitting" });
    const form = new FormData();
    form.append("facility_id", facilityId);
    form.append("kind", kind);
    form.append("as_of_date", asOfDate);
    form.append("file", file, file.name);
    try {
      const { data, error } = await client.POST("/v1/tapes", {
        // The contract types the binary `file` part as a string; the browser sends the File itself.
        body: { facility_id: facilityId, kind, as_of_date: asOfDate, file: file.name },
        bodySerializer: () => form,
      });
      if (data) {
        setState({ status: "idle" });
        return data.submission_id;
      }
      setState({ status: "error", error: error?.error });
    } catch {
      setState({ status: "error" });
    }
    return undefined;
  }

  return { state, upload };
}

export interface Progress {
  tape?: Tape;
  certificates: ListState<Certificate>;
  /** Present when polling stopped on an error; `error` absent means the bank did not answer. */
  failure?: { error?: ContractError };
  polling: boolean;
}

/**
 * Polls the tape and its certificates every POLL_MS until the bank reports COMPLETED or FAILED, the
 * page is left, or a read fails (decision 81). `checkAgain` resumes; `retry` asks the bank to resume
 * a FAILED tape and then polls again (decision 83).
 */
export function useTapeProgress(submissionId: string) {
  const { client } = useBankSession();
  const [certificateOffset, setCertificateOffset] = useState(0);
  const [round, setRound] = useState(0);
  const [progress, setProgress] = useState<Progress>({
    certificates: { status: "loading" },
    polling: true,
  });
  const [retryState, setRetryState] = useState<ActionState>({ status: "idle" });

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const stop = (failure: Progress["failure"]) =>
      setProgress((last) => ({ ...last, failure, polling: false }));
    const tick = async () => {
      try {
        const path = { submission_id: submissionId };
        const [tape, certificates] = await Promise.all([
          client.GET("/v1/tapes/{submission_id}", { params: { path } }),
          client.GET("/v1/certificates", {
            params: { query: { submission_id: submissionId, offset: certificateOffset } },
          }),
        ]);
        if (!active) return;
        if (!tape.data) return stop({ error: tape.error?.error });
        if (!certificates.data) return stop({ error: certificates.error?.error });
        const ended = END_STATUSES.includes(tape.data.status);
        setProgress({
          tape: tape.data,
          certificates: { status: "ready", page: certificates.data },
          polling: !ended,
        });
        if (!ended) timer = setTimeout(tick, POLL_MS);
      } catch {
        if (active) stop({});
      }
    };
    void tick();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [client, submissionId, certificateOffset, round]);

  /** Reads again from the event that asked for it, keeping the last tape on screen. */
  function restart(update: (last: Progress) => Progress = (last) => last) {
    setProgress((last) => ({ ...update(last), failure: undefined, polling: true }));
    setRound((r) => r + 1);
  }

  async function retry() {
    setRetryState({ status: "submitting" });
    try {
      const { data, error } = await client.POST("/v1/tapes/{submission_id}/retry", {
        params: { path: { submission_id: submissionId } },
      });
      if (!data) return setRetryState({ status: "error", error: error?.error });
      setRetryState({ status: "idle" });
      restart((last) => ({ ...last, tape: data }));
    } catch {
      setRetryState({ status: "error" });
    }
  }

  return {
    progress,
    setCertificateOffset: (offset: number) => {
      setCertificateOffset(offset);
      restart();
    },
    checkAgain: () => restart(),
    retry,
    retryState,
  };
}
