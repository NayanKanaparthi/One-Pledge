// The operator's console-only login, on the console server (SPEC 8.1; SPEC_DECISIONS 20, 50, 104).
// The server holds only the scrypt hash of the operator password and the session secret, read from
// its environment at call time; neither reaches the browser. Imported only by route handlers and
// the operator page's server component.
import { createHmac, scrypt, timingSafeEqual } from "node:crypto";

export const SESSION_COOKIE = "onepledge_operator";
/** Two hours; the operator signs in again after that (SPEC_DECISIONS 104). */
export const SESSION_SECONDS = 2 * 60 * 60;
const MAX_MEMORY = 256 * 1024 * 1024; // N*r*128 bytes is 128 MiB (SPEC_DECISIONS 50)

export interface OperatorSettings {
  passwordHash: string;
  sessionSecret: string;
}

/** The operator settings of the environment, or null when one is missing. */
export function operatorSettings(env: NodeJS.ProcessEnv = process.env): OperatorSettings | null {
  const passwordHash = env.OPERATOR_PASSWORD_HASH ?? "";
  const sessionSecret = env.CONSOLE_SESSION_SECRET ?? "";
  if (passwordHash === "" || sessionSecret === "") return null;
  return { passwordHash, sessionSecret };
}

interface ScryptHash {
  N: number;
  r: number;
  p: number;
  salt: Buffer;
  key: Buffer;
}

/** Reads `scrypt:N=131072,r=8,p=1:<salt>:<key>`, salt and key URL-safe base64 (SPEC_DECISIONS 50). */
export function parseScryptHash(stored: string): ScryptHash | null {
  const parts = stored.split(":");
  if (parts.length !== 4 || parts[0] !== "scrypt") return null;
  const params = new Map(parts[1]!.split(",").map((kv) => kv.split("=") as [string, string]));
  const [N, r, p] = ["N", "r", "p"].map((name) => Number(params.get(name)));
  const salt = Buffer.from(parts[2]!, "base64url");
  const key = Buffer.from(parts[3]!, "base64url");
  if (![N, r, p].every((n) => Number.isInteger(n) && n! > 0) || salt.length === 0) return null;
  if (key.length === 0) return null;
  return { N: N!, r: r!, p: p!, salt, key };
}

function derive(password: string, hash: ScryptHash): Promise<Buffer> {
  return new Promise((resolve, reject) =>
    scrypt(
      password,
      hash.salt,
      hash.key.length,
      { N: hash.N, r: hash.r, p: hash.p, maxmem: MAX_MEMORY },
      (error, key) => (error ? reject(error) : resolve(key)),
    ),
  );
}

// One verification at a time, so parallel attempts cannot each hold 128 MiB.
let queue: Promise<unknown> = Promise.resolve();

/** True when `password` matches the stored scrypt hash. Compared in constant time. */
export function verifyPassword(password: string, stored: string): Promise<boolean> {
  const hash = parseScryptHash(stored);
  if (!hash) return Promise.resolve(false);
  const run = queue.then(async () => {
    const key = await derive(password, hash);
    return key.length === hash.key.length && timingSafeEqual(key, hash.key);
  });
  queue = run.catch(() => undefined);
  return run;
}

function sign(secret: string, expires: string): string {
  return createHmac("sha256", secret).update(`operator.${expires}`).digest("base64url");
}

/** A session value `<expires-ms>.<HMAC-SHA256>`, valid for SESSION_SECONDS from `now`. */
export function createSession(secret: string, now = Date.now()): string {
  const expires = String(now + SESSION_SECONDS * 1000);
  return `${expires}.${sign(secret, expires)}`;
}

/** True for an unexpired session value signed with `secret`. */
export function verifySession(
  value: string | undefined,
  secret: string,
  now = Date.now(),
): boolean {
  if (!value) return false;
  const [expires, mac, extra] = value.split(".");
  if (!expires || !mac || extra !== undefined || !/^\d+$/.test(expires)) return false;
  const expected = Buffer.from(sign(secret, expires));
  const given = Buffer.from(mac);
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return false;
  return Number(expires) > now;
}

/** The session cookie's value from a request's Cookie header. */
export function sessionFromRequest(request: Request): string | undefined {
  const header = request.headers.get("cookie") ?? "";
  for (const part of header.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === SESSION_COOKIE) return rest.join("=");
  }
  return undefined;
}

/** The Set-Cookie value: httpOnly, SameSite=Strict, no Secure flag (the demo has no TLS, SPEC N6). */
export function sessionCookie(value: string, maxAge = SESSION_SECONDS): string {
  return `${SESSION_COOKIE}=${value}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${maxAge}`;
}
