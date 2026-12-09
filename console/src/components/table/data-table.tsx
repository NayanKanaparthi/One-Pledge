import type { Key, ReactNode } from "react";

import { cn } from "@/lib/utils";

/** One column: its header text and how a row's cell is shown. */
export interface Column<Row> {
  id: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** Numbers and money read best right-aligned. */
  align?: "left" | "right";
  /** Hides the header text visually, for a checkbox or action column; screen readers still hear it. */
  hideHeader?: boolean;
}

/** How a row looks: selected (accent bar) or new (a warm highlight that settles, once). */
export interface RowLook {
  selected?: boolean;
  fresh?: boolean;
  /** Extra classes for the row, for example a marked ledger row. */
  className?: string;
}

export interface DataTableProps<Row> {
  /** Names the table for screen readers and tests, for example "Loans". */
  caption: string;
  columns: readonly Column<Row>[];
  rows: readonly Row[];
  /** A stable key per row, normally the row's UUID. */
  rowKey: (row: Row) => Key;
  rowLook?: (row: Row) => RowLook;
}

/**
 * The shared table (design Ledger v4): a real table with a caption and column headers, a sticky
 * header on the subtle surface, 52px rows, numbers right-aligned. It shows rows as given. The
 * wrapper scrolls sideways when the table is wider than its card, so it is a named region that the
 * keyboard can focus and scroll (axe `scrollable-region-focusable`; SPEC_DECISIONS 115).
 */
export function DataTable<Row>({ caption, columns, rows, rowKey, rowLook }: DataTableProps<Row>) {
  return (
    <div
      role="region"
      aria-label={`${caption} table`}
      tabIndex={0}
      className="overflow-x-auto rounded-xl border border-line bg-surface"
    >
      <table className="op-table w-full border-collapse text-sm leading-5" data-testid="data-table">
        <caption className="sr-only">{caption}</caption>
        <thead className="text-left">
          <tr>
            {columns.map((column) => (
              <th
                key={column.id}
                scope="col"
                className={cn(
                  "sticky top-0 z-[1] border-b border-line bg-subtle px-4 py-2.5 text-[13px] leading-[18px] font-normal whitespace-nowrap text-ink-2",
                  column.align === "right" && "text-right",
                )}
              >
                {column.hideHeader ? (
                  <span className="sr-only">{column.header}</span>
                ) : (
                  column.header
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const look = rowLook?.(row);
            return (
              <tr
                key={rowKey(row)}
                data-testid="data-table-row"
                data-selected={look?.selected ? "yes" : undefined}
                data-fresh={look?.fresh ? "yes" : undefined}
                className={cn("[&:last-child>td]:border-b-0", look?.className)}
              >
                {columns.map((column) => (
                  <td
                    key={column.id}
                    className={cn(
                      "border-b border-line px-4 align-middle whitespace-nowrap",
                      column.align === "right" && "text-right tabular-nums",
                    )}
                  >
                    {column.cell(row)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
