"use client";

// The preview's playback (SPEC_DECISIONS 153): autoplay one step every 3.2 seconds, a pause and play
// toggle, and step buttons that show a step and pause. With reduced motion it opens on the last step,
// paused, and moves only when asked.
import { useEffect, useState } from "react";

import { useReducedMotion } from "@/lib/use-reduced-motion";

import { LAST_STEP } from "./story";

export const STEP_MS = 3200;

export interface Preview {
  step: number;
  playing: boolean;
  /** True while steps move by themselves and motion is allowed. */
  animate: boolean;
  toggle: () => void;
  show: (step: number) => void;
}

export function usePreview(): Preview {
  const reduced = useReducedMotion();
  const [own, setOwn] = useState({ step: 0, playing: true, chosen: false });
  const playing = own.chosen ? own.playing : !reduced;
  const step = own.chosen || !reduced ? own.step : LAST_STEP;

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(
      () => setOwn((s) => ({ ...s, step: (s.step + 1) % (LAST_STEP + 1) })),
      STEP_MS,
    );
    return () => clearInterval(timer);
  }, [playing]);

  return {
    step,
    playing,
    animate: playing && !reduced,
    toggle: () => setOwn({ step, playing: !playing, chosen: true }),
    show: (next) => setOwn({ step: next, playing: false, chosen: true }),
  };
}
