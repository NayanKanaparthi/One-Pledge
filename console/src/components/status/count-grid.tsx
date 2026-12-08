"use client";

// A grid of counts (design Ledger v4, CountGrid): each number as the bank returned it, in a uniform
// card, optionally with a link to the loans behind it. When `animate` turns on (the tape completes
// on screen) the numbers count up from 0 over 600 ms. The test id element always holds the exact
// value; the counting digits are decorative and hidden from screen readers.
import Link from "next/link";
import type { ReactNode } from "react";

import { useCountUp } from "@/lib/use-count-up";
import { cn } from "@/lib/utils";

export interface CountItem {
  key: string;
  label: string;
  value: number;
  testId?: string;
  /** Where the count's loans are listed; the link says "Show the loans". */
  href?: string;
  linkTestId?: string;
  /** A status pill in place of the label, for counts of one state. */
  pill?: ReactNode;
}

function Count({
  item,
  lead,
  animate,
  bare,
}: {
  item: CountItem;
  lead: boolean;
  animate: boolean;
  bare: boolean;
}) {
  const shown = useCountUp(item.value, animate);
  return (
    <div className={cn(bare ? "flex flex-col gap-1" : "op-count", !bare && !lead && "px-4 py-4")}>
      <dt className={item.pill ? "sr-only" : "text-[13px] leading-[18px] text-ink-2"}>
        {item.label}
      </dt>
      <dd
        className={cn(
          "font-semibold tracking-[-.02em]",
          lead ? "text-[40px] leading-[44px]" : "text-[22px] leading-7 font-normal",
        )}
      >
        <span aria-hidden="true">{shown}</span>
        <span className="sr-only" data-testid={item.testId}>
          {item.value}
        </span>
      </dd>
      {item.pill ? <dd className="self-start">{item.pill}</dd> : null}
      {item.href ? (
        <dd>
          <Link
            href={item.href}
            className="op-link inline-flex items-center gap-1 text-[13px] leading-[18px] font-semibold"
            data-testid={item.linkTestId}
          >
            Show the loans<span className="sr-only">: {item.label}</span>
            <span aria-hidden="true">→</span>
          </Link>
        </dd>
      ) : null}
    </div>
  );
}

export function CountGrid({
  items,
  lead = false,
  animate = false,
  columns,
  bare = false,
}: {
  items: readonly CountItem[];
  /** Lead counts are large (40px); the rest are smaller. */
  lead?: boolean;
  animate?: boolean;
  columns?: string;
  /** Numbers without their own cards, for use inside a card. */
  bare?: boolean;
}) {
  return (
    <dl
      className={cn(
        "grid gap-3",
        columns ??
          (lead ? "grid-cols-2 lg:grid-cols-4" : "grid-cols-2 sm:grid-cols-3 lg:grid-cols-6"),
      )}
    >
      {items.map((item) => (
        <Count key={item.key} item={item} lead={lead} animate={animate} bare={bare} />
      ))}
    </dl>
  );
}
