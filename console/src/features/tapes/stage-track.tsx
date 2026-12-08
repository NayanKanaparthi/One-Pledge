// The six stages of a tape in contract order, in the words of FULL scene 1: clean, check, scramble,
// lock (SPEC 7; SPEC_DECISIONS 82), drawn as the design's StageLine. A stage is marked done, with its
// time, only when the bank's stage_history holds it; nothing is inferred from the order. The next
// stage carries the one motion (a soft ring) while the tape is still moving; a FAILED tape marks its
// failed_stage in the danger tone. The line fills in the accent, staggered 90 ms per stage.
import type { CSSProperties } from "react";

import { StatusPill } from "@/components/status/status-pill";
import { formatClock } from "@/lib/format";

import type { Tape } from "./use-tapes";

export const STAGES: readonly { status: Tape["status"]; word: string }[] = [
  { status: "RECEIVED", word: "Received" },
  { status: "CLEANED", word: "Clean" },
  { status: "CHECKED", word: "Check" },
  { status: "TOKENIZED", word: "Scramble" },
  { status: "SUBMITTED", word: "Lock" },
  { status: "COMPLETED", word: "Completed" },
];

type Mark = "done" | "current" | "future" | "failed";

function marks(tape: Tape): Mark[] {
  const reached = STAGES.map(({ status }) => tape.stage_history.some((s) => s.status === status));
  const moving = tape.status !== "COMPLETED" && tape.status !== "FAILED";
  const next = reached.indexOf(false);
  return STAGES.map(({ status }, i) => {
    if (reached[i]) return "done";
    if (tape.status === "FAILED" && tape.failed_stage === status) return "failed";
    return moving && i === next ? "current" : "future";
  });
}

function Glyph({ mark }: { mark: Mark }) {
  if (mark === "done")
    return (
      <svg
        viewBox="0 0 12 12"
        width="12"
        height="12"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
      >
        <path d="M2.5 6.2l2.3 2.3 4.7-5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  if (mark === "failed")
    return (
      <svg viewBox="0 0 12 12" width="12" height="12" stroke="currentColor" strokeWidth="1.8">
        <path d="M3.2 3.2l5.6 5.6M8.8 3.2l-5.6 5.6" strokeLinecap="round" />
      </svg>
    );
  if (mark === "current") return <span className="size-1.5 rounded-full bg-current" />;
  return null;
}

/** The status pill of the tape, for the head of the stages card. */
export function TapeStatus({ tape }: { tape: Tape }) {
  return (
    <span data-testid="tape-status" className="inline-flex">
      <span className="sr-only">Status reported by the bank </span>
      <StatusPill value={tape.status} />
    </span>
  );
}

export function StageTrack({ tape }: { tape: Tape }) {
  const all = marks(tape);
  return (
    <div>
      <ol className="op-stages" aria-label="Stages">
        {STAGES.map(({ status, word }, i) => {
          const entry = tape.stage_history.find((stage) => stage.status === status);
          const filled = all[i] === "done" && all[i + 1] === "done";
          return (
            <li
              key={status}
              data-testid={`stage-${status}`}
              data-reached={entry ? "yes" : "no"}
              data-mark={all[i]}
              data-filled={filled ? "yes" : "no"}
              style={{ "--stagger": `${i * 90}ms` } as CSSProperties}
              className="op-stage flex flex-col gap-0.5"
            >
              <span className="op-stage-rule" aria-hidden="true">
                <i />
              </span>
              <span className="op-stage-mark" aria-hidden="true">
                <Glyph mark={all[i]!} />
              </span>
              <p className="text-[15px] leading-6 font-semibold">{word}</p>
              <p className="font-mono text-xs leading-[18px] text-ink-2">{status}</p>
              <p className="mt-2 font-mono text-sm leading-5" title={entry?.at}>
                {entry ? (
                  <>
                    <span aria-hidden="true">{formatClock(entry.at)}</span>
                    <span className="sr-only">{entry.at}</span>
                  </>
                ) : (
                  <span className="text-ink-2">Not yet</span>
                )}
              </p>
            </li>
          );
        })}
      </ol>
      {tape.status === "FAILED" ? (
        <p role="alert" className="mt-5 text-sm" data-testid="tape-failure">
          Failed at <span className="font-mono">{tape.failed_stage ?? "an unnamed stage"}</span>{" "}
          with <span className="font-mono">{tape.failure_code ?? "no failure code"}</span> after{" "}
          {tape.attempts} attempts.
        </p>
      ) : null}
    </div>
  );
}
