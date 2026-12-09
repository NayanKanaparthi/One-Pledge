// A metadata tag (bank code, tape kind, match basis, token kind, event type): neutral, mono, a
// hairline border and no tint, never a status colour (design Ledger v4). The text is the value as
// returned. States: plain, agreed (a check) and not agreed (a dash and a dashed border).
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type TagMark = "agreed" | "not-agreed";

function Mark({ mark }: { mark: TagMark }) {
  return (
    <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true" focusable="false">
      {mark === "agreed" ? (
        <path
          d="M2.5 6.2l2.3 2.3 4.7-5"
          fill="none"
          stroke="var(--ok)"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      ) : (
        <path d="M3 6h6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      )}
    </svg>
  );
}

export function Tag({
  value,
  testId,
  mark,
  className,
  children,
}: {
  value?: string;
  testId?: string;
  mark?: TagMark;
  className?: string;
  /** Content in place of `value`, for a tag made of parts. */
  children?: ReactNode;
}) {
  return (
    <span
      data-testid={testId}
      className={cn(
        "inline-flex h-[26px] shrink-0 items-center gap-1.5 rounded-md border border-line-strong bg-surface px-2.5 font-mono text-[13px] leading-none whitespace-nowrap text-neu",
        mark === "agreed" && "text-ink",
        mark === "not-agreed" && "border-dashed text-ink-2",
        className,
      )}
    >
      {mark ? <Mark mark={mark} /> : null}
      {children ?? value}
    </span>
  );
}
