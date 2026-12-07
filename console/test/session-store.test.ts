// One tab, one bank: the session store keeps only the bank and token (SPEC_DECISIONS 16, 72).
import { beforeEach, describe, expect, it } from "vitest";

import {
  clearSession,
  readSession,
  SESSION_KEY,
  writeSession,
} from "@/features/auth/session-store";

/** A Storage of its own, standing for one browser tab's sessionStorage. */
function tabStorage(): Storage {
  const values = new Map<string, string>();
  return {
    get length() {
      return values.size;
    },
    clear: () => values.clear(),
    getItem: (key) => values.get(key) ?? null,
    key: (index) => [...values.keys()][index] ?? null,
    removeItem: (key) => void values.delete(key),
    setItem: (key, value) => void values.set(key, value),
  };
}

describe("session store", () => {
  beforeEach(() => window.sessionStorage.clear());

  it("round-trips the bank and token, and stores nothing else", () => {
    writeSession({ bank: "HARBOR", token: "t-harbor" });
    expect(readSession()).toEqual({ bank: "HARBOR", token: "t-harbor" });
    expect(JSON.parse(window.sessionStorage.getItem(SESSION_KEY) ?? "")).toEqual({
      bank: "HARBOR",
      token: "t-harbor",
    });
    clearSession();
    expect(readSession()).toBeNull();
  });

  it("removes a malformed value or an unknown bank", () => {
    for (const raw of ["not json", '{"bank":"ACME","token":"t"}', '{"bank":"HARBOR"}', "null"]) {
      window.sessionStorage.setItem(SESSION_KEY, raw);
      expect(readSession(), raw).toBeNull();
      expect(window.sessionStorage.getItem(SESSION_KEY)).toBeNull();
    }
  });

  it("keeps two tabs independent: Harbor in one, Northgate in the other", () => {
    const tabA = tabStorage();
    const tabB = tabStorage();
    writeSession({ bank: "HARBOR", token: "t-harbor" }, tabA);
    writeSession({ bank: "NORTHGATE", token: "t-northgate" }, tabB);
    expect(readSession(tabA)).toEqual({ bank: "HARBOR", token: "t-harbor" });
    expect(readSession(tabB)).toEqual({ bank: "NORTHGATE", token: "t-northgate" });
    clearSession(tabA);
    expect(readSession(tabA)).toBeNull();
    expect(readSession(tabB)).toEqual({ bank: "NORTHGATE", token: "t-northgate" });
  });
});
