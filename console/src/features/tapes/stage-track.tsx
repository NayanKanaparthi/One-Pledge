// The six stages of a tape in contract order, in the words of FULL scene 1: clean, check, scramble,
// lock (SPEC 7; SPEC_DECISIONS 82), drawn as a connected stage line (DESIGN_DIRECTION 4.2). A stage
// is marked, with its time, only when the bank's stage_history holds it; nothing is inferred from
// the status or the order. The one motion: a stage's mark fills in as the bank reports it.
import { StatusPill } from "@/components/status/status-pill";

import type { Tape } from "./use-tapes";

export const STAGES: readonly { status: Tape["status"]; word: string }[] = [
  { status: "RECEIVED", word: "Received" },
  { status: "CLEANED", word: "Clean" },
  { status: "CHECKED", word: "Check" },
  { status: "TOKENIZED", word: "Scramble" },
  { status: "SUBMITTED", word: "Lock" },
  { status: "COMPLETED", word: "Certificate" },
];

export function StageTrack({ tape }: { tape: Tape }) {
  return (
    <div>
      <p className="flex items-center gap-2 text-sm" data-testid="tape-status">
        <span className="text-muted-foreground">Status reported by the bank</span>
        <StatusPill value={tape.status} size="lg" />
      </p>
      <ol className="op-stages mt-6" aria-label="Stages">
        {STAGES.map(({ status, word }) => {
          const entry = tape.stage_history.find((stage) => stage.status === status);
          return (
            <li
              key={status}
              data-testid={`stage-${status}`}
              data-reached={entry ? "yes" : "no"}
              className="op-stage text-sm"
            >
              <span className="op-stage-mark" aria-hidden="true">
                {entry ? (
                  <svg
                    viewBox="0 0 16 16"
                    width="10"
                    height="10"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.5"
                  >
                    <path d="M3.5 8.5l3 3 6-7" />
                  </svg>
                ) : null}
              </span>
              <p className="font-medium">{word}</p>
              <p className="font-mono text-xs text-muted-foreground">{status}</p>
              <p className="mt-1 font-mono text-xs">
                {entry ? (
                  <>
                    {entry.at.slice(0, 10)}
                    <wbr />
                    {entry.at.slice(10)}
                  </>
                ) : (
                  "Not yet"
                )}
              </p>
            </li>
          );
        })}
      </ol>
      {tape.status === "FAILED" ? (
        <p role="alert" className="mt-4 text-sm" data-testid="tape-failure">
          Failed at <span className="font-mono">{tape.failed_stage ?? "an unnamed stage"}</span>{" "}
          with <span className="font-mono">{tape.failure_code ?? "no failure code"}</span> after{" "}
          {tape.attempts} attempts.
        </p>
      ) : null}
    </div>
  );
}
