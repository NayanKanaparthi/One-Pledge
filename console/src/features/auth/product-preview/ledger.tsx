// The preview's ledger card (design Preview): sample hash-chained rows that appear as the story
// reaches them, joined to the registry by a short accent path.
import { Box, Label } from "./parts";
import { LAST_STEP, ledgerAt } from "./story";

export function PreviewLedger({ step, animate }: { step: number; animate: boolean }) {
  const rows = ledgerAt(step);
  const fill = step >= LAST_STEP ? (step === LAST_STEP && animate ? "go" : "full") : undefined;
  return (
    <div className="relative h-[166px]">
      <span
        aria-hidden="true"
        className="absolute -top-[18px] right-24 h-[18px] w-0.5 overflow-hidden bg-line"
      >
        <i className="pv-vfill" data-fill={fill} />
      </span>
      <Box reach current={step === LAST_STEP} className="!block h-[166px] px-3.5 py-2.5">
        <div className="mb-1 flex items-baseline justify-between">
          <Label>ledger, hash-chained</Label>
          <Label>seq · event · hash</Label>
        </div>
        {rows.length === 0 ? (
          <p className="pt-2 text-xs text-ink-2">Nothing written yet.</p>
        ) : (
          <ul>
            {rows.map((e) => (
              <li
                key={e.seq}
                className="pv-row flex h-6 items-center gap-3 border-t border-[#efede8] font-mono text-[11px] leading-[14px]"
              >
                <span className="w-9 text-ink-2">{e.seq}</span>
                <span className="rounded border border-line-strong bg-surface px-1.5 py-0.5 text-neu">
                  {e.type}
                </span>
                <span className="ml-auto text-neu">{e.hash}</span>
              </li>
            ))}
          </ul>
        )}
      </Box>
    </div>
  );
}
