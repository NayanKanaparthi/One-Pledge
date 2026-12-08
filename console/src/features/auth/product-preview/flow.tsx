// The preview's upper row (design Preview): banks, the checks inside each bank, the two key holders
// and the shared registry with its codes and a certificate. Every value is sample data (story.ts).
import { Box, Connector, Label, Pill } from "./parts";
import { CHECKS, CLEAN_BANK, SAMPLE_BANKS, codesAt } from "./story";

export function Flow({ step, animate }: { step: number; animate: boolean }) {
  return (
    <div className="relative flex h-[272px] items-start">
      <div className="flex w-[124px] shrink-0 flex-col gap-2">
        <Label>banks</Label>
        {SAMPLE_BANKS.map((name) => {
          const alert = step >= 4 && name !== CLEAN_BANK;
          return (
            <Box
              key={name}
              reach
              current={step === 0 || (step === 4 && alert)}
              className="gap-[5px]"
            >
              <span className="text-sm leading-[18px] font-semibold">{name}</span>
              <span className="font-mono text-[11px] leading-[14px] text-neu">PLEDGE tape</span>
              {alert ? <Pill tone="problem">Alert</Pill> : null}
            </Box>
          );
        })}
      </div>
      <Connector n={1} step={step} animate={animate} />
      <div className="flex w-[168px] shrink-0 flex-col gap-2">
        <Label>inside each bank</Label>
        <Box reach={step >= 1} current={step === 1}>
          <span className="text-[13px] leading-[18px] font-semibold">Clean, then check</span>
          <ul className="flex flex-col gap-[5px] font-mono text-[10.5px] leading-[14px] text-neu">
            {CHECKS.map((check) => (
              <li key={check} className="flex justify-between">
                {check} <b className="font-semibold text-ok">PASS</b>
              </li>
            ))}
          </ul>
        </Box>
        <Box reach={step >= 1} current={step === 1}>
          <Pill tone="attention">HELD_LOCAL</Pill>
          <span className="text-xs text-neu">
            Failing loans stop here and never leave the bank.
          </span>
        </Box>
      </div>
      <Connector n={2} step={step} animate={animate} />
      <div className="flex w-[120px] shrink-0 flex-col gap-2">
        <Label>key holders</Label>
        {["Key holder 1", "Key holder 2"].map((holder) => (
          <Box key={holder} reach={step >= 2} current={step === 2} className="px-[11px] py-2">
            <span className="text-[12.5px] leading-4 font-semibold">{holder}</span>
          </Box>
        ))}
        <Box reach={step >= 2} current={step === 2} className="gap-1 !bg-row-hover">
          <span className="font-mono text-[11px] leading-[14px]">d6e73e97…</span>
          <span className="text-[11.5px] leading-[15px] text-neu">
            A scrambled code. Nobody can turn it back into a VIN.
          </span>
        </Box>
      </div>
      <Connector n={3} step={step} animate={animate} />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <Label>shared registry</Label>
        <Box reach={step >= 3} current={step === 3 || step === 4} className="gap-0 px-[11px] py-1">
          {codesAt(step).map((c, i) => (
            <div
              key={c.code}
              className={`flex h-[26px] items-center justify-between gap-1.5 ${i ? "border-t border-[#efede8]" : ""}`}
            >
              <span className="font-mono text-[11px] leading-[14px]">{c.code}</span>
              <Pill tone={c.tone}>{c.result}</Pill>
            </div>
          ))}
        </Box>
        <Box reach={step >= 5} current={step === 5} className="gap-1">
          <span className="flex items-center justify-between gap-1.5">
            <span className="text-[13px] leading-[18px] font-semibold">Certificate</span>
            <Pill tone="good">VERIFIED</Pill>
          </span>
          <span className="text-xs text-neu">500 loans, signed</span>
          <span className="font-mono text-[11px] leading-[14px] text-neu">2952c41a…74a7414af</span>
        </Box>
      </div>
    </div>
  );
}
