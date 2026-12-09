// @vitest-environment node
// The operator's console-only login (SPEC 8.1; SPEC_DECISIONS 20, 50, 104): the scrypt hash format
// secrets.sh writes, the signed session value, and the sign-in route's cookie and refusals.
import { randomBytes, scryptSync } from "node:crypto";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DELETE, POST, dynamic } from "@/app/api/operator/session/route";
import {
  SESSION_COOKIE,
  SESSION_SECONDS,
  createSession,
  parseScryptHash,
  verifyPassword,
  verifySession,
} from "@/lib/operator/session";

const PASSWORD = "correct-horse-battery";
const SECRET = "test-session-secret-0123456789";

/** A hash in the format of infra/scripts/secrets.sh (SPEC_DECISIONS 50), with the given cost. */
function hashOf(password: string, N = 1024, r = 8, p = 1): string {
  const salt = randomBytes(16);
  const key = scryptSync(password, salt, 32, { N, r, p, maxmem: 256 * 1024 * 1024 });
  return `scrypt:N=${N},r=${r},p=${p}:${salt.toString("base64url")}:${key.toString("base64url")}`;
}

const HASH = hashOf(PASSWORD);

function signIn(body: unknown, headers: Record<string, string> = {}) {
  return POST(
    new Request("http://localhost:3000/api/operator/session", {
      method: "POST",
      headers: { "Content-Type": "application/json", host: "localhost:3000", ...headers },
      body: JSON.stringify(body),
    }),
  );
}

describe("password check", () => {
  it("accepts the password of a hash at the stack's cost N=131072 and rejects another", async () => {
    const real = hashOf(PASSWORD, 131072);
    expect(await verifyPassword(PASSWORD, real)).toBe(true);
    expect(await verifyPassword(`${PASSWORD}x`, real)).toBe(false);
  });

  it("rejects a malformed hash instead of throwing", async () => {
    expect(parseScryptHash("sha256:abc")).toBeNull();
    expect(parseScryptHash("scrypt:N=x,r=8,p=1:AAAA:AAAA")).toBeNull();
    expect(await verifyPassword(PASSWORD, "scrypt:N=1024,r=8,p=1::")).toBe(false);
  });
});

describe("session value", () => {
  it("is valid until it expires and only with its own secret", () => {
    const now = 1_800_000_000_000;
    const value = createSession(SECRET, now);
    expect(verifySession(value, SECRET, now + 1000)).toBe(true);
    expect(verifySession(value, "another-secret", now + 1000)).toBe(false);
    expect(verifySession(value, SECRET, now + SESSION_SECONDS * 1000 + 1)).toBe(false);
  });

  it("refuses a value whose expiry was changed or whose signature was forged", () => {
    const now = 1_800_000_000_000;
    const [expires, mac] = createSession(SECRET, now).split(".");
    const later = String(Number(expires) + 3_600_000);
    expect(verifySession(`${later}.${mac}`, SECRET, now)).toBe(false);
    expect(verifySession(`${expires}.${"A".repeat(mac!.length)}`, SECRET, now)).toBe(false);
    expect(verifySession(`${expires}.${mac}.x`, SECRET, now)).toBe(false);
    expect(verifySession(undefined, SECRET, now)).toBe(false);
  });
});

describe("POST and DELETE /api/operator/session", () => {
  beforeEach(() => {
    vi.stubEnv("OPERATOR_PASSWORD_HASH", HASH);
    vi.stubEnv("CONSOLE_SESSION_SECRET", SECRET);
  });
  afterEach(() => vi.unstubAllEnvs());

  it("sets an httpOnly, SameSite=Strict session cookie for the right password", async () => {
    const response = await signIn({ password: PASSWORD });
    expect(response.status).toBe(204);
    const cookie = response.headers.get("Set-Cookie") ?? "";
    expect(cookie).toMatch(new RegExp(`^${SESSION_COOKIE}=\\d+\\.[\\w-]+;`));
    expect(cookie).toContain("HttpOnly");
    expect(cookie).toContain("SameSite=Strict");
    expect(cookie).toContain("Path=/");
    const value = cookie.split(";")[0]!.split("=")[1];
    expect(verifySession(value, SECRET)).toBe(true);
    expect(dynamic).toBe("force-dynamic");
  });

  it("answers 401 for a wrong password, sets no cookie and never repeats what was typed", async () => {
    const response = await signIn({ password: "wrong-guess-123" });
    expect(response.status).toBe(401);
    expect(response.headers.get("Set-Cookie")).toBeNull();
    const text = await response.text();
    expect(JSON.parse(text).error.code).toBe("UNAUTHENTICATED");
    expect(text).not.toContain("wrong-guess-123");
    expect(text).not.toContain(HASH);
  });

  it("refuses a sign-in posted from another origin before checking anything", async () => {
    const response = await signIn({ password: PASSWORD }, { origin: "http://evil.example" });
    expect(response.status).toBe(403);
    expect(response.headers.get("Set-Cookie")).toBeNull();
  });

  it("answers 422 to a body without a password", async () => {
    expect((await signIn({})).status).toBe(422);
    expect((await signIn({ password: 7 })).status).toBe(422);
  });

  it("answers 503 and sets nothing when the console has no operator settings", async () => {
    vi.stubEnv("OPERATOR_PASSWORD_HASH", "");
    const response = await signIn({ password: PASSWORD });
    expect(response.status).toBe(503);
    expect(response.headers.get("Set-Cookie")).toBeNull();
  });

  it("clears the cookie on sign-out", () => {
    const cookie = DELETE().headers.get("Set-Cookie") ?? "";
    expect(cookie).toMatch(new RegExp(`^${SESSION_COOKIE}=;`));
    expect(cookie).toContain("Max-Age=0");
  });
});
