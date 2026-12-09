// roles.ts is the SPEC 6.2 role table, and the only role map (SPEC_DECISIONS 9, 10, 76).
import { describe, expect, it } from "vitest";

import {
  canDo,
  canSee,
  navFor,
  ROLE_ACTIONS,
  ROLE_SCREENS,
  SCREENS,
  type Role,
  type ScreenId,
} from "@/config/roles";

const BANK_DATA: ScreenId[] = ["facilities", "tapes", "loans", "alerts", "certificates"];

describe("roles.ts", () => {
  it("gives each role the screens of the SPEC 6.2 table", () => {
    expect(ROLE_SCREENS).toEqual({
      ANALYST: BANK_DATA,
      CREDIT_OFFICER: BANK_DATA,
      ADMIN: ["auditor"],
    });
  });

  it("shows ADMIN, the auditor, no bank data screen", () => {
    for (const screen of BANK_DATA) expect(canSee("ADMIN", screen)).toBe(false);
    expect(canSee("ADMIN", "auditor")).toBe(true);
    expect(canSee("ANALYST", "auditor")).toBe(false);
    expect(canSee("CREDIT_OFFICER", "auditor")).toBe(false);
  });

  it("gives each role the actions of the SPEC 6.2 table", () => {
    const sorted = (role: Role) => [...ROLE_ACTIONS[role]].sort();
    expect(sorted("ANALYST")).toEqual(["START_REVIEW", "UPLOAD_BACK_BOOK", "UPLOAD_PLEDGE"]);
    expect(sorted("CREDIT_OFFICER")).toEqual([
      "REGISTRY_SYNC",
      "RELEASE_LOANS",
      "RETRY_TAPE",
      "START_REVIEW",
      "SUBMIT_POSITION",
      "UPLOAD_BACK_BOOK",
      "UPLOAD_PLEDGE",
      "UPLOAD_RELEASE",
    ]);
    expect(sorted("ADMIN")).toEqual(["VERIFY_INTEGRITY"]);
    expect(canDo("ANALYST", "RELEASE_LOANS")).toBe(false);
    expect(canDo("ANALYST", "SUBMIT_POSITION")).toBe(false);
    expect(canDo("ADMIN", "UPLOAD_PLEDGE")).toBe(false);
  });

  it("links only built screens, in the role's order", () => {
    const built = Object.values(SCREENS).filter((screen) => screen.built);
    for (const role of ["ANALYST", "CREDIT_OFFICER", "ADMIN"] as const) {
      const expected = ROLE_SCREENS[role]
        .map((id) => SCREENS[id])
        .filter((screen) => built.includes(screen))
        .map(({ href, label }) => ({ href, label }));
      expect(navFor(role)).toEqual(expected);
    }
  });
});
