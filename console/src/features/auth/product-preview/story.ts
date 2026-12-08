// The sign-in preview's story (design Preview; SPEC_DECISIONS 153): seven fixed steps with sample
// banks, codes and ledger rows. Display only: none of it comes from a bank or the registry, and none
// of it is a real loan.

export const CAPTIONS: readonly string[] = [
  "Each bank uploads a loan tape into its own console.",
  "The bank cleans and checks its rows. Loans that fail stay inside the bank.",
  "Two independent key holders turn each loan into a scrambled code.",
  "The bank sends only codes. The registry locks each one.",
  "A code another bank already holds is a conflict. Each bank gets an alert about its own loan, and neither learns who the other is.",
  "Each batch of up to 500 loans gets a signed certificate.",
  "Every registry action is written to the hash-chained ledger, with signed checkpoints.",
];

export const LAST_STEP = CAPTIONS.length - 1;

export const SAMPLE_BANKS: readonly string[] = ["Harbor", "Northgate", "Calder"];

/** The bank that uploads the clean loan: it gets no alert at the conflict step. */
export const CLEAN_BANK = "Northgate";

export const CHECKS: readonly string[] = ["TITLE_EXISTS", "LIENHOLDER", "PAYMENTS", "CONTRACT"];

export type Tone = "good" | "problem" | "attention" | "neutral";

export interface SampleCode {
  code: string;
  result: string;
  tone: Tone;
}

/** The registry codes as they read at a step: pending before the registry step, then locked. */
export function codesAt(step: number): readonly SampleCode[] {
  const codes: readonly [string, boolean][] = [
    ["4b1f02c9…", false],
    ["91aa7e30…", false],
    ["d6e73e97…", true],
    ["0c58d1fe…", false],
  ];
  return codes.map(([code, clashes]) => {
    if (step < 3) return { code, result: "PENDING", tone: "neutral" };
    if (clashes && step >= 4) return { code, result: "CONFLICT", tone: "problem" };
    return { code, result: "LOCKED", tone: "good" };
  });
}

export interface SampleEvent {
  seq: number;
  type: string;
  hash: string;
  /** The step from which the row is on the ledger. */
  from: number;
}

const LEDGER: readonly SampleEvent[] = [
  { seq: 4612, type: "LOCK_ACQUIRED", hash: "643488ea…69ffac7d", from: 3 },
  { seq: 4613, type: "LOCK_ACQUIRED", hash: "1f0e9b2c…a4d07e51", from: 3 },
  { seq: 4614, type: "CONFLICT_DETECTED", hash: "8be27c03…5d19f6a2", from: 4 },
  { seq: 4615, type: "CERTIFICATE_ISSUED", hash: "42e3c0cf…c71b08e9", from: 5 },
  { seq: 4616, type: "CHECKPOINT_SIGNED", hash: "7d886b4f…2ab9be37", from: 6 },
];

export function ledgerAt(step: number): readonly SampleEvent[] {
  return LEDGER.filter((event) => step >= event.from);
}
