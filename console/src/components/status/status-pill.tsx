// The one status pill (docs/layer3/DESIGN_DIRECTION.md section 3, "The status pill"): icon, word
// and colour together, never colour alone. The word is the value exactly as returned, so a test or
// a reader without colour reads the same thing (SPEC_DECISIONS 131).
import { cn } from "@/lib/utils";

import { StatusIcon } from "./status-icon";
import { toneOf, type Tone } from "./tones";

const PILL: Readonly<Record<Tone, string>> = {
  good: "bg-good-bg text-good-fg border-good-line/60",
  problem: "bg-problem-bg text-problem-fg border-problem-line/60",
  attention: "bg-attention-bg text-attention-fg border-attention-line/60",
  neutral: "bg-neutral-bg text-neutral-fg border-neutral-line/60",
};

export interface StatusPillProps {
  /** The status value, for example LOCKED. Shown as is. */
  value: string;
  /** Overrides the tone the map gives, for a label that is not an enum value. */
  tone?: Tone;
  testId?: string;
  size?: "sm" | "lg";
  className?: string;
}

export function StatusPill({ value, tone, testId, size = "sm", className }: StatusPillProps) {
  const t = tone ?? toneOf(value);
  return (
    <span
      data-testid={testId}
      data-tone={t}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border font-sans font-medium whitespace-nowrap",
        size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-sm",
        PILL[t],
        className,
      )}
    >
      <StatusIcon tone={t} className="shrink-0" />
      {value}
    </span>
  );
}
