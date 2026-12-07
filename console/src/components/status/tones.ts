// The status tone map (docs/layer3/DESIGN_DIRECTION.md section 3; SPEC_DECISIONS 131). It picks a
// colour and icon for a contract enum value the bank or registry returned, for presentation only.
// It decides nothing and turns no value into another; a value it does not list is neutral.

export type Tone = "good" | "problem" | "attention" | "neutral";

const TONES: Readonly<Record<string, Tone>> = {
  // Good, done.
  COMPLETED: "good",
  LOCKED: "good",
  PASS: "good",
  OK: "good",
  ACTIVE: "good",
  // Problem.
  CONFLICT: "problem",
  FAILED: "problem",
  FAIL: "problem",
  BROKEN: "problem",
  REJECTED: "problem",
  EXACT: "problem",
  ESCALATED: "problem",
  CONFIRMED: "problem",
  // Needs attention, or still in progress.
  HELD_LOCAL: "attention",
  REVIEWING: "attention",
  LIKELY: "attention",
  OPEN: "attention",
  SUSPENDED: "attention",
  RECEIVED: "attention",
  CLEANED: "attention",
  CHECKED: "attention",
  TOKENIZED: "attention",
  SUBMITTED: "attention",
};

/** The tone of a status value; neutral (PENDING, RELEASED, UNKNOWN, NEW and anything unlisted). */
export function toneOf(value: string | null | undefined): Tone {
  return (value !== null && value !== undefined && TONES[value]) || "neutral";
}

/** The CSS class that sets the --tone-* variables (globals.css). */
export function toneClass(tone: Tone): string {
  return `op-tone-${tone}`;
}
