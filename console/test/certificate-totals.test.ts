// The one calculation of the console: certificate summaries added field by field, and the written-out
// mapping to the tape count each is read against (SPEC_DECISIONS 38, 87; RUBRIC SC-02).
import { describe, expect, it } from "vitest";

import {
  SUMMARY_FIELDS,
  SUMMARY_TO_TAPE_COUNT,
  sumSummaries,
} from "@/features/certificates/certificate-totals";

describe("certificate totals", () => {
  it("maps each summary field to the tape count of scenes_onboarding SUMMARY_COUNTS", () => {
    expect(SUMMARY_TO_TAPE_COUNT).toEqual({
      checked: "items_submitted",
      locked: "items_locked",
      held: "items_conflict",
      released: "items_released",
      rejected: "items_rejected",
    });
    expect(SUMMARY_FIELDS).toEqual(["checked", "locked", "held", "released", "rejected"]);
  });

  it("adds every field over every certificate", () => {
    const sum = sumSummaries([
      { summary: { checked: 500, locked: 498, held: 1, released: 0, rejected: 1 } },
      { summary: { checked: 500, locked: 500, held: 0, released: 0, rejected: 0 } },
      { summary: { checked: 91, locked: 0, held: 70, released: 20, rejected: 1 } },
    ]);
    expect(sum).toEqual({ checked: 1091, locked: 998, held: 71, released: 20, rejected: 2 });
  });

  it("is all zero for no certificates", () => {
    expect(sumSummaries([])).toEqual({ checked: 0, locked: 0, held: 0, released: 0, rejected: 0 });
  });
});
