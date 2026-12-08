"use client";

// What OnePledge sees (SPEC 7 scene 6, 8.1; SPEC_DECISIONS 3, 107): the registry's latest checkpoint
// and every ledger event with its codes-only payload, and a search that narrows the fetched events
// to those containing the typed text. A car ID gives no hit because the registry holds only codes.
import { useState } from "react";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { StatusIcon } from "@/components/status/status-icon";
import { FIELD } from "@/components/ui/controls";

import { CheckpointView } from "./checkpoint-view";
import { matchEvents } from "./ledger-search";
import { LedgerTable } from "./ledger-table";
import { useLedger, type LedgerEventPage } from "./use-ledger";
import { cn } from "@/lib/utils";

function Ledger({ page }: { page: LedgerEventPage }) {
  const [text, setText] = useState("");
  const searching = text.trim() !== "";
  const shown = matchEvents(page.events, text);
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 id="events-heading" className="text-xl leading-7 font-semibold">
          Ledger events
        </h2>
        <p className="text-sm text-ink-2" data-testid="ledger-count">
          {page.events.length} events fetched, up to head seq {page.head_seq}.
        </p>
        <form role="search" className="ml-auto w-full sm:w-96" onSubmit={(e) => e.preventDefault()}>
          <label className="flex items-center gap-2.5 text-[13px] text-ink-2">
            Search
            <input
              type="search"
              className={cn(FIELD, "font-mono")}
              data-testid="ledger-search"
              placeholder="Event type, hash or code"
              value={text}
              autoComplete="off"
              spellCheck={false}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
        </form>
      </div>
      {searching ? (
        <p className="mb-3 text-[13px] text-neu" role="status" data-testid="ledger-hits">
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
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-[32px] leading-10 font-semibold tracking-[-0.02em]">
          What OnePledge sees
        </h1>
        <p
          className="flex items-center gap-2.5 self-start rounded-lg bg-subtle px-3.5 py-2.5 text-sm text-neu"
          data-testid="codes-only-note"
        >
          <StatusIcon tone="neutral" className="shrink-0" />
          Codes, hashes and registry ids only, by design. OnePledge cannot turn a code back into a
          car, a borrower or an amount.
        </p>
      </div>
      <CheckpointView />
      <section aria-labelledby="events-heading">
        {ledger.status === "loading" ? <LoadingState what="the ledger" /> : null}
        {ledger.status === "error" ? <ErrorState error={ledger.error} /> : null}
        {ledger.status === "ready" ? <Ledger page={ledger.data} /> : null}
        {ledger.status !== "ready" ? (
          <h2 id="events-heading" className="sr-only">
            Ledger events
          </h2>
        ) : null}
      </section>
    </div>
  );
}
