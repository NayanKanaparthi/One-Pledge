// The console server's registry client (SPEC 8; SPEC_DECISIONS 3, 21, 29, 105). Typed by
// contracts/registry.yaml (SPEC_DECISIONS 14). It sends the auditor key as `X-API-Key`; the key and
// the registry URL are read from the server's environment at call time and never reach the browser.
// Only route handlers import this file.
import createClient from "openapi-fetch";

import type { components, paths } from "@/generated/registry";

export type LedgerEvent = components["schemas"]["LedgerEvent"];
export type LedgerEventPage = components["schemas"]["LedgerEventPage"];
export type SignedCheckpoint = components["schemas"]["SignedCheckpoint"];
type RegistryError = components["schemas"]["ErrorResponse"]["error"];

/** The registry's page limit maximum (`registry.yaml` `paths./v1/ledger/events.get`). */
export const PAGE_LIMIT = 1000;

/**
 * What a registry read gave: the data; or the registry's HTTP status and error body; or why there
 * was no answer: the console lacks a setting, or the registry could not be reached.
 */
export type RegistryAnswer<Data> =
  | { ok: true; data: Data }
  | { ok: false; status: number; error?: RegistryError }
  | { ok: false; missing: "settings" | "answer" };

/** The registry client with the auditor key, or null when the environment lacks a setting. */
function auditorClient(env: NodeJS.ProcessEnv = process.env) {
  const baseUrl = env.REGISTRY_URL ?? "";
  const key = env.REGISTRY_AUDITOR_API_KEY ?? "";
  if (baseUrl === "" || key === "") return null;
  return createClient<paths>({ baseUrl, headers: { "X-API-Key": key } });
}

const NOT_CONFIGURED = { ok: false, missing: "settings" } as const;
const NO_ANSWER = { ok: false, missing: "answer" } as const;

async function eventsPage(
  client: NonNullable<ReturnType<typeof auditorClient>>,
  afterSeq: number,
  view: "full" | "headers",
  limit = PAGE_LIMIT,
): Promise<RegistryAnswer<LedgerEventPage>> {
  try {
    const { data, error, response } = await client.GET("/v1/ledger/events", {
      params: { query: { after_seq: afterSeq, limit, view } },
    });
    if (data) return { ok: true, data };
    return { ok: false, status: response.status, error: error?.error };
  } catch {
    return NO_ANSWER;
  }
}

/**
 * Every ledger event with payloads (`view=full`), up to the `head_seq` of the first page and no
 * further (SPEC_DECISIONS 29): pages of 1000 by `after_seq`. An empty page also ends the read.
 */
export async function readFullLedger(): Promise<RegistryAnswer<LedgerEventPage>> {
  const client = auditorClient();
  if (!client) return NOT_CONFIGURED;
  const first = await eventsPage(client, 0, "full");
  if (!first.ok) return first;
  const head = first.data.head_seq;
  const events = first.data.events.filter((e) => e.seq <= head);
  while (events.length > 0 && events[events.length - 1]!.seq < head) {
    const next = await eventsPage(client, events[events.length - 1]!.seq, "full");
    if (!next.ok) return next;
    if (next.data.events.length === 0) break;
    events.push(...next.data.events.filter((e) => e.seq <= head));
  }
  return { ok: true, data: { events, head_seq: head } };
}

/** The newest signed checkpoint (`GET /v1/checkpoints/latest`). */
export async function readLatestCheckpoint(): Promise<RegistryAnswer<SignedCheckpoint>> {
  const client = auditorClient();
  if (!client) return NOT_CONFIGURED;
  try {
    const { data, error, response } = await client.GET("/v1/checkpoints/latest");
    if (data) return { ok: true, data };
    return { ok: false, status: response.status, error: error?.error };
  } catch {
    return NO_ANSWER;
  }
}

/** Events shown on each side of a seq on the Auditor screen (SPEC_DECISIONS 112). */
export const HEADERS_AROUND = 5;

/** The hash chain header fields of `registry.yaml` LedgerEvent: everything but the payload. */
export type LedgerHeader = Omit<LedgerEvent, "payload">;
export interface LedgerHeaderPage {
  events: LedgerHeader[];
  head_seq: number;
}

/**
 * The ledger headers around one seq (SPEC_DECISIONS 24, 112): `view=headers` only, five events on
 * each side. Each event is rebuilt from the header fields, so no payload can pass through even if
 * the registry sent one.
 */
export async function readLedgerHeaders(seq: number): Promise<RegistryAnswer<LedgerHeaderPage>> {
  const client = auditorClient();
  if (!client) return NOT_CONFIGURED;
  const page = await eventsPage(
    client,
    Math.max(0, seq - HEADERS_AROUND - 1),
    "headers",
    2 * HEADERS_AROUND + 1,
  );
  if (!page.ok) return page;
  const events = page.data.events.map((e) => ({
    seq: e.seq,
    event_type: e.event_type,
    payload_hash: e.payload_hash,
    prev_hash: e.prev_hash,
    event_hash: e.event_hash,
    recorded_at: e.recorded_at,
    schema_version: e.schema_version,
  }));
  return { ok: true, data: { events, head_seq: page.data.head_seq } };
}
