"use client";

// A machine value (code, hash, id, seq, timestamp, a VIN on a bank screen) in the mono font, with
// click-to-copy and a short "Copied" (docs/layer3/DESIGN_DIRECTION.md section 3; SPEC_DECISIONS
// 134). The test id sits on an element whose text is exactly the value, even when it is truncated
// in the middle on screen. The value is copied to the clipboard and sent nowhere else.
import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

const TAIL = 8;

export interface MonoValueProps {
  value: string;
  /** Names the value for the copy button, for example "payload hash". */
  label: string;
  testId?: string;
  /** Shows the head with an ellipsis and keeps the last 8 characters, for long hashes. */
  truncate?: boolean;
  className?: string;
}

export function MonoValue({ value, label, testId, truncate, className }: MonoValueProps) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 1500);
    return () => clearTimeout(timer);
  }, [copied]);

  const copy = () => {
    navigator.clipboard?.writeText(value).then(
      () => setCopied(true),
      () => setCopied(false),
    );
  };

  const split = truncate && value.length > TAIL * 2;
  return (
    <span
      className={cn("inline-flex max-w-full min-w-0 items-center gap-1 align-middle", className)}
    >
      <span
        data-testid={testId}
        title={value}
        className={cn("font-mono text-xs", split ? "op-mid" : "break-all")}
      >
        {split ? (
          <>
            <span className="op-mid-head">{value.slice(0, -TAIL)}</span>
            <span className="op-mid-tail">{value.slice(-TAIL)}</span>
          </>
        ) : (
          value
        )}
      </span>
      <button
        type="button"
        onClick={copy}
        aria-label={`Copy ${label}`}
        className="grid size-6 shrink-0 place-items-center rounded-md text-ink-muted hover:bg-accent hover:text-ink focus-visible:outline-2 focus-visible:outline-ring"
      >
        <svg
          viewBox="0 0 16 16"
          width="12"
          height="12"
          aria-hidden="true"
          focusable="false"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
        >
          <rect x="5.5" y="5.5" width="8" height="8" rx="1.5" />
          <path d="M10.5 3.5v-.5a1 1 0 0 0-1-1h-6a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h.5" />
        </svg>
      </button>
      <span aria-live="polite" className="text-xs text-good-fg">
        {copied ? "Copied" : ""}
      </span>
    </span>
  );
}
