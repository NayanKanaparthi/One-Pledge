// Shared control styles, design Ledger v4 (SPEC_DECISIONS 146): 40px tall, 8px radius, hover
// darkens, press scales to 0.98, a 2px accent focus ring. Classes only; behaviour stays in each
// component.

const BASE =
  "inline-flex h-10 items-center justify-center gap-2 rounded-lg border px-4 text-sm leading-none font-semibold whitespace-nowrap transition-[background-color,border-color,color,transform] duration-150 active:scale-[.98] disabled:cursor-not-allowed disabled:opacity-45 disabled:active:scale-100";

/** A secondary button: white with a strong hairline. */
export const BUTTON = `${BASE} border-line-strong bg-surface text-ink hover:bg-subtle`;

/** The screen's one primary action, in the accent. */
export const PRIMARY_BUTTON = `${BASE} border-accent bg-accent text-white hover:border-accent-hover hover:bg-accent-hover active:border-accent-press active:bg-accent-press disabled:hover:bg-accent`;

/** A quiet button with no border, for Cancel and secondary actions beside a primary one. */
export const GHOST_BUTTON = `${BASE} border-transparent bg-transparent text-ink hover:bg-subtle`;

/** Danger-confirm: used only for Confirm release. */
export const DANGER_BUTTON = `${BASE} border-bad bg-bad text-white hover:border-[#951d13] hover:bg-[#951d13]`;

/** A text input or select: 40px, strong hairline, 8px radius. */
export const FIELD =
  "block h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-[15px] text-ink transition-colors duration-150 hover:border-[#aba598]";

/** A multi-line field. */
export const TEXTAREA =
  "block w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-[15px] leading-6 text-ink transition-colors duration-150 hover:border-[#aba598]";

/** A form label above its field. */
export const LABEL = "block text-sm leading-5 font-semibold text-ink";

/** An in-text link in the accent. */
export const LINK = "op-link";
