"use client";

// What OnePledge sees (SPEC 7 scene 6, 8.1; SPEC_DECISIONS 3, 107): the registry's latest checkpoint
// and every ledger event with its codes-only payload, and a search that narrows the fetched events
// to those containing the typed text. A car ID gives no hit because the registry holds only codes.
import { useState } from "react";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusIcon } from "@/components/status/status-icon";

import { CheckpointView } from "./checkpoint-view";
import { matchEvents } from "./ledger-search";
import { LedgerTable } from "./ledger-table";
import { useLedger, type LedgerEventPage } from "./use-ledger";

const FIELD =
  "mt-1 block w-full max-w-md rounded-lg border border-input bg-surface px-3 py-2 font-mono text-sm text-ink focus-visible:outline-2 focus-visible:outline-ring";

function Ledger({ page }: { page: LedgerEventPage }) {
  const [text, setText] = useState("");
  const searching = text.trim() !== "";
  const shown = matchEvents(page.events, text);
  return (
    <>
      <p className="mb-4 text-sm" data-testid="ledger-count">
        {page.events.length} events fetched, up to head seq {page.head_seq}.
      </p>
      <form role="search" className="mb-4" onSubmit={(e) => e.preventDefault()}>
        <label className="block text-sm font-medium">
          Search the fetched events
          <input
            type="search"
            className={FIELD}
            data-testid="ledger-search"
            value={text}
            autoComplete="off"
            spellCheck={false}
            onChange={(e) => setText(e.target.value)}
          />
        </label>
      </form>
      {searching ? (
        <p className="mb-2 text-sm font-medium" role="status" data-testid="ledger-hits">
          {shown.length} of {page.events.length} events contain the typed text.
        </p>
      ) : null}
      <LedgerTable
        key={text.trim().toLowerCase()}
        events={shown}
        emptyMessage={searching ? "No event contains the typed text." : "The ledger has no event."}
      />
    </>
  );
}

export function OperatorScreen() {
  const ledger = useLedger();
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">What OnePledge sees</h1>
      <p className="mt-2 max-w-prose text-muted-foreground">
        The registry&apos;s ledger as it stores it: codes and registry ids only, no loan value.
      </p>
      <p
        className="mt-4 mb-6 flex max-w-prose items-start gap-2 rounded-xl border border-border bg-surface px-4 py-3 text-sm text-muted-foreground"
        data-testid="codes-only-note"
      >
        <StatusIcon tone="neutral" className="mt-1 shrink-0" />
        By design, this view shows scrambled codes, hashes and registry ids. OnePledge cannot turn a
        code back into a car, a borrower or an amount.
      </p>
      <h2 className="mb-2 text-lg font-semibold">Latest checkpoint</h2>
      <CheckpointView />
      <h2 className="mt-8 mb-2 text-lg font-semibold">Ledger events</h2>
      {ledger.status === "loading" ? <LoadingState what="the ledger" /> : null}
      {ledger.status === "error" ? <ErrorState error={ledger.error} /> : null}
      {ledger.status === "ready" ? <Ledger page={ledger.data} /> : null}
    </>
  );
}
