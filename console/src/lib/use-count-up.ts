"use client";

// Counts a number up from 0 over 600 ms with a cubic ease-out, for display only (design Ledger v4,
// CountGrid). The value shown at rest is always the value given; with reduced motion, or in tests
// without requestAnimationFrame, it shows the value at once. It computes nothing about the data.
import { useEffect, useRef, useState } from "react";

const DURATION_MS = 600;

function reducedMotion(): boolean {
  return (
    typeof window === "undefined" ||
    typeof window.requestAnimationFrame !== "function" ||
    typeof window.matchMedia !== "function" ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/** The number to show now. Counts up once, when `animate` first becomes true. */
export function useCountUp(value: number, animate: boolean): number {
  const [shown, setShown] = useState<number | null>(null);
  const done = useRef(false);
  useEffect(() => {
    if (!animate || done.current || reducedMotion()) return;
    done.current = true;
    const start = performance.now();
    let frame = 0;
    const step = (now: number) => {
      const p = Math.min(1, (now - start) / DURATION_MS);
      setShown(p < 1 ? Math.round(value * (1 - Math.pow(1 - p, 3))) : null);
      if (p < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => {
      cancelAnimationFrame(frame);
      done.current = false;
    };
  }, [animate, value]);
  return shown ?? value;
}
