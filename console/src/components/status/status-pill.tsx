// The one status pill (design Ledger v4, SPEC_DECISIONS 146): icon, word and colour together, never
// colour alone. Text on tint, uppercase, 26px tall (34px in banners), fades in. The word is the value
// exactly as returned, so a test or a reader without colour reads the same thing. At most one per
// table row; never clickable.
import { cn } from "@/lib/utils";

import { StatusIcon } from "./status-icon";
import { toneOf, type Tone } from "./tones";

const PILL: Readonly<Record<Tone, string>> = {
  good: "bg-ok-bg text-ok",
  problem: "bg-bad-bg text-bad",
  attention: "bg-warn-bg text-warn",
  neutral: "bg-neu-bg text-neu",
};

export interface StatusPillProps {
  /** The status value, for example LOCKED. Shown as is. */
  value: string;
  /** Overrides the tone the map gives, for a label that is not an enum value. */
  tone?: Tone;
  testId?: string;
  size?: "sm" | "lg";
  /** A white pill, for use on a tinted banner. */
  onTint?: boolean;
  className?: string;
}

export function StatusPill({
  value,
  tone,
  testId,
  size = "sm",
  onTint,
  className,
}: StatusPillProps) {
  const t = tone ?? toneOf(value);
  return (
    <span
      data-testid={testId}
      data-tone={t}
      className={cn(
        "op-pin inline-flex shrink-0 items-center rounded-full font-sans leading-none font-semibold tracking-[.04em] whitespace-nowrap uppercase",
        size === "sm" ? "h-[26px] gap-1.5 px-3 text-xs" : "h-[34px] gap-2 px-3.5 text-sm",
        PILL[t],
        onTint && "bg-surface",
        className,
      )}
    >
      <StatusIcon tone={t} className="shrink-0" />
      {value}
    </span>
  );
}
