import type { Tone } from "./tones";

/** The icon of a tone: check, cross, exclamation or dot. Decorative: the word carries the meaning. */
export function StatusIcon({ tone, className }: { tone: Tone; className?: string }) {
  return (
    <svg
      viewBox="0 0 16 16"
      width="12"
      height="12"
      aria-hidden="true"
      focusable="false"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {tone === "good" ? <path d="M3.5 8.5l3 3 6-7" /> : null}
      {tone === "problem" ? <path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /> : null}
      {tone === "attention" ? (
        <>
          <path d="M8 3.5v5.5" />
          <path d="M8 12.25v.25" />
        </>
      ) : null}
      {tone === "neutral" ? <circle cx="8" cy="8" r="3" fill="currentColor" stroke="none" /> : null}
    </svg>
  );
}
