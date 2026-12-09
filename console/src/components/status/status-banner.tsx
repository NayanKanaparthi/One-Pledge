// The status banner that leads a detail screen (design Ledger v4): the answer first. Full width,
// tint background, a large white pill, one headline sentence and a facts row. Enters with a 200 ms
// fade and a 4 px rise. Its tone comes from the status value the screen shows (SPEC_DECISIONS 131).
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { StatusPill } from "./status-pill";
import { toneClass, toneOf, type Tone } from "./tones";

export interface StatusBannerProps {
  /** The status value that sets the tone and the pill's word, for example BROKEN. */
  status: string;
  tone?: Tone;
  /** The test id of the pill, whose text is exactly `status`. */
  pillTestId?: string;
  /** The headline sentence. */
  title: ReactNode;
  /** The facts row under the headline. */
  children?: ReactNode;
  testId?: string;
  headingLevel?: 2 | 3;
}

export function StatusBanner({
  status,
  tone,
  pillTestId,
  title,
  children,
  testId,
  headingLevel = 2,
}: StatusBannerProps) {
  const t = tone ?? toneOf(status);
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <div
      className={cn("op-banner flex flex-col gap-3", toneClass(t))}
      data-testid={testId}
      data-tone={t}
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <StatusPill value={status} tone={t} size="lg" onTint testId={pillTestId} />
        <Heading className="text-xl leading-7 font-semibold tracking-[-.01em]">{title}</Heading>
      </div>
      {children ? (
        <div className="flex flex-wrap items-center gap-x-7 gap-y-2 text-sm leading-5 text-neu">
          {children}
        </div>
      ) : null}
    </div>
  );
}

/** One fact in a banner's facts row: a label and its value. */
export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span>{label}</span>
      <span className="text-ink">{children}</span>
    </span>
  );
}
