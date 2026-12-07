// The data set's steps, read from manifest.json (SPEC 9; SPEC_DECISIONS 11). The bank, facility, kind
// and as-of date of each step come from here, never from a table copied into code. answer_key/ is
// never read.
import { readFileSync } from "node:fs";
import path from "node:path";

import { REPO } from "./env";

export type BankCode = "HARBOR" | "NORTHGATE" | "CALDER";

export interface Step {
  stepId: string;
  bank: BankCode;
  facilityCode: string;
  kind: "BACK_BOOK" | "PLEDGE" | "RELEASE";
  asOfDate: string;
  /** Absolute path of the tape file on the host. */
  file: string;
  uploaderRole: "ANALYST" | "CREDIT_OFFICER";
}

interface RawStep {
  step_id: string;
  bank_code: BankCode;
  facility_code: string;
  kind: Step["kind"];
  as_of_date: string;
  file: string;
  uploader_role: Step["uploaderRole"];
}

export const DATA_DIR = path.join(
  REPO,
  "var",
  "data",
  `${process.env.PROFILE ?? "full"}-${process.env.SEED ?? "20261117"}`,
);

function steps(): Step[] {
  const manifest = JSON.parse(readFileSync(path.join(DATA_DIR, "manifest.json"), "utf-8")) as {
    steps: RawStep[];
  };
  return manifest.steps.map((s) => ({
    stepId: s.step_id,
    bank: s.bank_code,
    facilityCode: s.facility_code,
    kind: s.kind,
    asOfDate: s.as_of_date,
    file: path.join(DATA_DIR, s.file),
    uploaderRole: s.uploader_role,
  }));
}

/** The manifest step with this id, for example S08. */
export function step(stepId: string): Step {
  const found = steps().find((s) => s.stepId === stepId);
  if (!found) throw new Error(`${stepId} is not a step of ${path.basename(DATA_DIR)}`);
  return found;
}
