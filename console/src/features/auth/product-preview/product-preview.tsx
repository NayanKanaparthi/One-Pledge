"use client";

// The sign-in product preview (design Preview; SPEC_DECISIONS 153): a seven-step story of how a
// pledge moves from a bank tape to the hash-chained ledger. Sample data only; it calls no API.
import { PreviewControls } from "./controls";
import { Flow } from "./flow";
import { PreviewLedger } from "./ledger";
import { usePreview } from "./use-preview";

export function ProductPreview() {
  const preview = usePreview();
  return (
    <div
      className="relative flex h-[680px] w-[760px] flex-col gap-[18px] overflow-hidden rounded-xl border border-line bg-surface px-8 pt-7 pb-6 tabular-nums"
      data-testid="product-preview"
    >
      <div className="pv-grid" aria-hidden="true" />
      <div className="relative flex flex-col gap-1.5">
        <p className="font-mono text-xs leading-4 text-ink-2">how OnePledge works</p>
        <h2 className="text-2xl leading-[30px] font-semibold tracking-[-0.02em]">
          Every car loan pledged once.{" "}
          <span className="text-ink-2">No bank shows its loan book.</span>
        </h2>
      </div>
      <Flow step={preview.step} animate={preview.animate} />
      <PreviewLedger step={preview.step} animate={preview.animate} />
      <PreviewControls preview={preview} />
    </div>
  );
}
