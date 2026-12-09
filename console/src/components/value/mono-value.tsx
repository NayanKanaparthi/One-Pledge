"use client";

// A machine value (code, hash, id, seq, timestamp, a VIN on a bank screen) in the mono font, with
// click-to-copy (design Ledger v4; SPEC_DECISIONS 134, 146). Truncation keeps the last 9 characters.
// The copy icon shows on hover and focus; "Copied" shows for 1.2 s and is announced politely. The
// test id sits on an element whose text is exactly the value, even when truncated on screen. The
// value is copied to the clipboard and sent nowhere else.
import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

const TAIL = 9;
const COPIED_MS = 1200;

export interface MonoValueProps {
  value: string;
  /** Names the value for the copy button, for example "payload hash". */
  label: string;
  testId?: string;
  /** Shows the head with an ellipsis and keeps the last 9 characters, for long hashes. */
  truncate?: boolean;
  className?: string;
}

function CopyIcon() {
  return (
    <svg
      viewBox="0 0 16 16"
      width="15"
      height="15"
      aria-hidden="true"
      focusable="false"
      fill="none"
    >
      <rect x="5" y="5" width="9" height="9" rx="2" stroke="currentColor" strokeWidth="1.4" />
      <path
        d="M11 3.5V3a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h.5"
        stroke="currentColor"
        strokeWidth="1.4"
      />
    </svg>
  );
}

export function MonoValue({ value, label, testId, truncate, className }: MonoValueProps) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), COPIED_MS);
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
      data-mv=""
      className={cn("inline-flex max-w-full min-w-0 items-center gap-1 align-middle", className)}
    >
      <span
        data-testid={testId}
        title={value}
        className={cn("font-mono text-sm leading-5", split ? "op-mid" : "break-all")}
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
        className={cn(
          "op-copy grid size-7 shrink-0 place-items-center rounded-md text-ink-2 hover:bg-subtle hover:text-ink",
          copied && "bg-subtle text-ink opacity-100",
        )}
      >
        <CopyIcon />
      </button>
      <span aria-live="polite" className="inline-flex">
        {copied ? (
          <span className="op-pin inline-flex h-[22px] items-center rounded-full bg-ink px-2 text-xs leading-none font-semibold text-white">
            Copied
          </span>
        ) : null}
      </span>
    </span>
  );
}
