// @vitest-environment node
// The console's registry routes (SPEC 8.1; SPEC_DECISIONS 3, 20, 21, 29, 105): every one refuses a
// request without the operator session and then calls nothing; with it, the auditor key goes to the
// registry only, `view=full` is asked for, paging stops at the head seq, and errors carry no key,
// URL or stack trace.
import { readdirSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET as getCheckpoint } from "@/app/api/registry/checkpoint/route";
import { GET as getLedger } from "@/app/api/registry/ledger/route";
import { SESSION_COOKIE, createSession } from "@/lib/operator/session";

const KEY = "opa_test-auditor-key-ABCDEFGHIJKLMNOPQRSTUVWXYZ0123";
const SECRET = "test-session-secret-0123456789";
const REGISTRY = "http://registry.test:8400";
const ROUTES_DIR = path.resolve(__dirname, "..", "src", "app", "api", "registry");

interface Seen {
  url: URL;
  key: string | null;
}

function stubRegistry(answer: (url: URL) => Response) {
  const seen: Seen[] = [];
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(input, init);
    const url = new URL(request.url);
    seen.push({ url, key: request.headers.get("X-API-Key") });
    return answer(url);
  });
  return seen;
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function event(seq: number) {
  const hash = seq.toString(16).padStart(64, "0");
  return {
    seq,
    event_type: "LOCK_ACQUIRED",
    payload_hash: hash,
    prev_hash: hash,
    event_hash: hash,
    recorded_at: "2026-12-07T10:00:00Z",
    schema_version: 1,
    payload: { lock_id: `lock-${seq}` },
  };
}

/** A registry whose ledger has `head` events, and `extra` more written after the first read. */
function ledger(head: number, extra = 0) {
  let calls = 0;
  return (url: URL) => {
    calls += 1;
    const after = Number(url.searchParams.get("after_seq"));
    const limit = Number(url.searchParams.get("limit"));
    const top = calls === 1 ? head : head + extra;
    const events = [];
    for (let s = after + 1; s <= Math.min(after + limit, top); s++) events.push(event(s));
    return json({ events, head_seq: top });
  };
}

const request = (cookie?: string) =>
  new Request("http://localhost:3000/api/registry/x", {
    headers: cookie ? { cookie: `${SESSION_COOKIE}=${cookie}` } : {},
  });

/** Every route.ts under src/app/api/registry/, as a path relative to that folder. */
function routeFiles(dir = ROUTES_DIR): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return routeFiles(full);
    return entry.name === "route.ts" ? [path.relative(ROUTES_DIR, full)] : [];
  });
}

describe("registry routes", () => {
  beforeEach(() => {
    vi.stubEnv("REGISTRY_URL", REGISTRY);
    vi.stubEnv("REGISTRY_AUDITOR_API_KEY", KEY);
    vi.stubEnv("OPERATOR_PASSWORD_HASH", "scrypt:N=1024,r=8,p=1:AAAA:AAAA");
    vi.stubEnv("CONSOLE_SESSION_SECRET", SECRET);
  });
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("finds the operator's two routes under src/app/api/registry/", () => {
    expect(routeFiles().sort()).toEqual(["checkpoint/route.ts", "ledger/route.ts"]);
  });

  it.each(routeFiles())(
    "%s answers 401 without the session, or with a forged one, and calls nothing",
    async (file) => {
      const seen = stubRegistry(() => json({}));
      const route = (await import(path.join(ROUTES_DIR, file))) as {
        GET: (r: Request) => Promise<Response>;
      };
      for (const cookie of [undefined, "1999999999999.forged", createSession("other-secret")]) {
        const response = await route.GET(request(cookie));
        expect(response.status).toBe(401);
        expect((await response.json()).error.code).toBe("UNAUTHENTICATED");
      }
      expect(seen).toEqual([]);
    },
  );

  it("reads view=full with the auditor key, to the registry only, and never returns the key", async () => {
    const seen = stubRegistry(ledger(3));
    const response = await getLedger(request(createSession(SECRET)));
    expect(response.status).toBe(200);
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    const text = await response.text();
    expect(text).not.toContain(KEY);
    expect(JSON.parse(text).events.map((e: { seq: number }) => e.seq)).toEqual([1, 2, 3]);
    expect(seen).toHaveLength(1);
    expect(seen[0]!.url.origin).toBe(REGISTRY);
    expect(seen[0]!.url.pathname).toBe("/v1/ledger/events");
    expect(seen[0]!.url.searchParams.get("view")).toBe("full");
    expect(seen[0]!.url.searchParams.get("limit")).toBe("1000");
    expect(seen[0]!.key).toBe(KEY);
  });

  it("pages by after_seq up to the first head_seq and not past it", async () => {
    const seen = stubRegistry(ledger(2500, 40));
    const body = await (await getLedger(request(createSession(SECRET)))).json();
    expect(body.head_seq).toBe(2500);
    expect(body.events).toHaveLength(2500);
    expect(body.events[2499].seq).toBe(2500);
    expect(seen.map((s) => s.url.searchParams.get("after_seq"))).toEqual(["0", "1000", "2000"]);
  });

  it("reads the latest checkpoint with the auditor key", async () => {
    const checkpoint = {
      body: { schema_version: 1, checkpoint_seq: 9, last_event_seq: 40, head_hash: "a".repeat(64) },
      signature: "s",
      signing_key_id: "registry-local-1",
    };
    const seen = stubRegistry(() => json(checkpoint));
    const response = await getCheckpoint(request(createSession(SECRET)));
    expect(await response.json()).toEqual(checkpoint);
    expect(seen.map((s) => [s.url.pathname, s.key])).toEqual([["/v1/checkpoints/latest", KEY]]);
  });

  it("answers 502 with the registry's own error, never its status as the session's", async () => {
    const refused = { error: { code: "FORBIDDEN", message: "Not allowed.", request_id: "rq-1" } };
    stubRegistry(() => json(refused, 403));
    const response = await getLedger(request(createSession(SECRET)));
    expect(response.status).toBe(502);
    expect(await response.json()).toEqual(refused);
  });

  it("answers 502 with a fixed sentence when the registry is down: no URL, key or stack", async () => {
    vi.stubGlobal("fetch", async () => {
      throw new TypeError(`fetch failed: connect ECONNREFUSED ${REGISTRY} ${KEY}`);
    });
    const response = await getLedger(request(createSession(SECRET)));
    expect(response.status).toBe(502);
    const text = await response.text();
    expect(JSON.parse(text).error.message).toBe("The registry did not answer.");
    for (const leak of [REGISTRY, "registry.test", KEY, "ECONNREFUSED", "at "]) {
      expect(text).not.toContain(leak);
    }
  });

  it("answers 503 and calls nothing when the console has no registry key", async () => {
    vi.stubEnv("REGISTRY_AUDITOR_API_KEY", "");
    const seen = stubRegistry(() => json({}));
    const response = await getCheckpoint(request(createSession(SECRET)));
    expect(response.status).toBe(503);
    expect(seen).toEqual([]);
  });
});
