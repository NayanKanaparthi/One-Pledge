// The operator's search (SPEC 8.1; SPEC_DECISIONS 3, 107): a text match over the events already
// fetched, on the same text the table shows. It decides nothing about loans; it only narrows what is
// on screen. The typed text is never sent anywhere.
import type { LedgerEvent } from "./use-ledger";

/** The text of one event as the table shows it: seq, type, time, the three hashes and the payload. */
export function eventText(event: LedgerEvent): string {
  return [
    String(event.seq),
    event.event_type,
    event.recorded_at,
    event.payload_hash,
    event.prev_hash,
    event.event_hash,
    payloadText(event),
  ].join("\n");
}

export function payloadText(event: LedgerEvent): string {
  return event.payload === undefined ? "" : JSON.stringify(event.payload, null, 2);
}

/** The events whose text contains the trimmed text, ignoring case; every event for empty text. */
export function matchEvents(events: readonly LedgerEvent[], text: string): readonly LedgerEvent[] {
  const wanted = text.trim().toLowerCase();
  if (wanted === "") return events;
  return events.filter((event) => eventText(event).toLowerCase().includes(wanted));
}
