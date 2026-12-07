// The bank session of one tab: the bank and its token in sessionStorage, nothing else
// (SPEC 6.2; SPEC_DECISIONS 16, 72). The role always comes from GET /v1/auth/me.
import { bankByCode, type BankCode } from "@/config/banks";

export const SESSION_KEY = "onepledge.bankSession";

export interface BankSession {
  bank: BankCode;
  token: string;
}

function browserStorage(): Storage | undefined {
  return typeof window === "undefined" ? undefined : window.sessionStorage;
}

/** The tab's session, or null. A value of another shape is removed. */
export function readSession(storage = browserStorage()): BankSession | null {
  const raw = storage?.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value === "object" && value !== null) {
      const { bank, token } = value as Record<string, unknown>;
      const known = typeof bank === "string" ? bankByCode(bank) : undefined;
      if (known && typeof token === "string" && token.length > 0) {
        return { bank: known.code, token };
      }
    }
  } catch {
    // Not JSON: removed below.
  }
  storage?.removeItem(SESSION_KEY);
  return null;
}

export function writeSession(session: BankSession, storage = browserStorage()): void {
  storage?.setItem(SESSION_KEY, JSON.stringify({ bank: session.bank, token: session.token }));
}

export function clearSession(storage = browserStorage()): void {
  storage?.removeItem(SESSION_KEY);
}
