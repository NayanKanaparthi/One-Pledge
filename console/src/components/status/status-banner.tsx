// The status banner that leads a detail screen (docs/layer3/DESIGN_DIRECTION.md principle 1): the
// answer first. Its tone comes from the status value the screen shows (SPEC_DECISIONS 131).
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { StatusIcon } from "./status-icon";
import { toneClass, toneOf, type Tone } from "./tones";

export interface StatusBannerProps {
  /** The status value that sets the tone, for example BROKEN. */
  status: string;
  tone?: Tone;
  /** The banner's heading content; it holds the status word. */
  title: ReactNode;
  children?: ReactNode;
  testId?: string;
  headingLevel?: 2 | 3;
}

export function StatusBanner({
  status,
  tone,
  title,
  children,
  testId,
  headingLevel = 2,
}: StatusBannerProps) {
  const t = tone ?? toneOf(status);
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className={cn("op-banner", toneClass(t))} data-testid={testId} data-tone={t}>
      <div className="flex items-start gap-3">
        <span className="mt-1 grid size-6 shrink-0 place-items-center rounded-full bg-surface text-[var(--tone-fg)] ring-1 ring-[var(--tone-line)]">
          <StatusIcon tone={t} />
        </span>
        <div className="min-w-0 flex-1">
          <Heading className="text-lg font-semibold tracking-tight">{title}</Heading>
          {children ? <div className="mt-1 text-sm">{children}</div> : null}
        </div>
      </div>
    </div>
  );
}
