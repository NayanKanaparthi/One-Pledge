// A properties rail (design Ledger v4, after Linear): the same fields in the same order on every
// record, label above value, hairline rows. Values are given by the screen, as returned.
import type { ReactNode } from "react";

export interface Property {
  label: string;
  value: ReactNode;
}

export function PropertiesRail({
  title,
  items,
  footer,
}: {
  title: string;
  items: readonly Property[];
  footer?: ReactNode;
}) {
  return (
    <aside aria-label={title} className="op-card self-start">
      <h2 className="pb-4 text-base leading-6 font-semibold">{title}</h2>
      <dl>
        {items.map((item) => (
          <div key={item.label} className="border-t border-line py-3">
            <dt className="text-[13px] leading-[18px] text-ink-2">{item.label}</dt>
            <dd className="mt-1.5 min-w-0 text-sm leading-5">{item.value}</dd>
          </div>
        ))}
      </dl>
      {footer ? (
        <p className="border-t border-line pt-4 text-[13px] leading-[18px] text-ink-2">{footer}</p>
      ) : null}
    </aside>
  );
}
