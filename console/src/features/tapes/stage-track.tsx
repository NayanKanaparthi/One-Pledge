// The six stages of a tape in contract order, in the words of FULL scene 1: clean, check, scramble,
// lock (SPEC 7; SPEC_DECISIONS 82). A stage is marked, with its time, only when the bank's
// stage_history holds it; nothing is inferred from the status or the order.
import { cn } from "@/lib/utils";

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
      <p className="text-sm" data-testid="tape-status">
        Status reported by the bank: <span className="font-mono font-medium">{tape.status}</span>
      </p>
      <ol className="mt-3 grid gap-2 sm:grid-cols-6" aria-label="Stages">
        {STAGES.map(({ status, word }) => {
          const entry = tape.stage_history.find((stage) => stage.status === status);
          return (
            <li
              key={status}
              data-testid={`stage-${status}`}
              data-reached={entry ? "yes" : "no"}
              className={cn(
                "rounded-md border px-3 py-2 text-sm",
                entry ? "border-primary bg-accent" : "border-dashed border-border",
              )}
            >
              <p className="font-medium">{word}</p>
              <p className="font-mono text-xs text-muted-foreground">{status}</p>
              <p className="mt-1 text-xs">{entry ? entry.at : "Not yet"}</p>
            </li>
          );
        })}
      </ol>
      {tape.status === "FAILED" ? (
        <p role="alert" className="mt-3 text-sm" data-testid="tape-failure">
          Failed at <span className="font-mono">{tape.failed_stage ?? "an unnamed stage"}</span>{" "}
          with <span className="font-mono">{tape.failure_code ?? "no failure code"}</span> after{" "}
          {tape.attempts} attempts.
        </p>
      ) : null}
    </div>
  );
}
