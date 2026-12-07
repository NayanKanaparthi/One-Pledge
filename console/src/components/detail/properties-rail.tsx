// A properties rail (docs/layer3/DESIGN_DIRECTION.md 4.4, after Linear): the same fields in the same
// order on every record, label above value. Values are given by the screen, as returned.
import type { ReactNode } from "react";

export interface Property {
  label: string;
  value: ReactNode;
}

export function PropertiesRail({ title, items }: { title: string; items: readonly Property[] }) {
  return (
    <aside aria-label={title} className="op-card self-start">
      <h2 className="mb-3 text-sm font-medium text-ink-muted">{title}</h2>
      <dl className="space-y-3 text-sm">
        {items.map((item) => (
          <div key={item.label}>
            <dt className="text-ink-muted">{item.label}</dt>
            <dd className="mt-0.5 min-w-0">{item.value}</dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}
