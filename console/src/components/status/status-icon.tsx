import type { Tone } from "./tones";

/** The icon of a tone: check, cross, exclamation or dot. Decorative: the word carries the meaning. */
export function StatusIcon({ tone, className }: { tone: Tone; className?: string }) {
  return (
    <svg
      viewBox="0 0 12 12"
      width="12"
      height="12"
      aria-hidden="true"
      focusable="false"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {tone === "good" ? <path d="M2.5 6.2l2.3 2.3 4.7-5" /> : null}
      {tone === "problem" ? <path d="M3.2 3.2l5.6 5.6M8.8 3.2l-5.6 5.6" /> : null}
      {tone === "attention" ? (
        <>
          <path d="M6 2.4v4.4" />
          <circle cx="6" cy="9.3" r="1.05" fill="currentColor" stroke="none" />
        </>
      ) : null}
      {tone === "neutral" ? (
        <circle cx="6" cy="6" r="2.6" fill="currentColor" stroke="none" />
      ) : null}
    </svg>
  );
}
