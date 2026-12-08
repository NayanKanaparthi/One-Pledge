// Small display pieces of the sign-in preview (design Preview): a box that is reached, current or
// not yet reached, a small pill, a mono label and a connector whose accent path fills in.
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import type { Tone } from "./story";

export function Box({
  reach,
  current,
  className,
  children,
}: {
  reach: boolean;
  current: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn("pv-box", className)}
      data-reach={reach ? "yes" : undefined}
      data-cur={current ? "yes" : undefined}
    >
      {children}
    </div>
  );
}

const TONES: Readonly<Record<Tone, string>> = {
  good: "bg-ok-bg text-ok",
  problem: "bg-bad-bg text-bad",
  attention: "bg-warn-bg text-warn",
  neutral: "bg-neu-bg text-neu",
};

export function Pill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={cn("pv-pill self-start", TONES[tone])}>{children}</span>;
}

export function Label({ children }: { children: ReactNode }) {
  return <p className="font-mono text-xs leading-4 text-ink-2">{children}</p>;
}

/** How a path at stage `n` reads at `step`: empty, filling now, or full. */
export function fillAt(n: number, step: number, animate: boolean): "go" | "full" | undefined {
  if (step > n) return "full";
  if (step === n) return animate ? "go" : "full";
  return undefined;
}

export function Connector({ n, step, animate }: { n: number; step: number; animate: boolean }) {
  return (
    <div className="pv-conn" aria-hidden="true" data-fill={fillAt(n, step, animate)}>
      <i />
      <b />
    </div>
  );
}
