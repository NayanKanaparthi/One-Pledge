import type { Key, ReactNode } from "react";

import { cn } from "@/lib/utils";

/** One column: its header text and how a row's cell is shown. */
export interface Column<Row> {
  id: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** Numbers and money read best right-aligned. */
  align?: "left" | "right";
}

export interface DataTableProps<Row> {
  /** Names the table for screen readers and tests, for example "Loans". */
  caption: string;
  columns: readonly Column<Row>[];
  rows: readonly Row[];
  /** A stable key per row, normally the row's UUID. */
  rowKey: (row: Row) => Key;
}

/**
 * The shared table: a real table with a caption and column headers. It shows rows as given. The
 * wrapper scrolls sideways when the table is wider than the page, so it is a named region that the
 * keyboard can focus and scroll (axe `scrollable-region-focusable`; SPEC_DECISIONS 115).
 */
export function DataTable<Row>({ caption, columns, rows, rowKey }: DataTableProps<Row>) {
  return (
    <div
      role="region"
      aria-label={`${caption} table`}
      tabIndex={0}
      className="overflow-x-auto rounded-xl border border-border bg-surface focus-visible:outline-2 focus-visible:outline-ring"
    >
      <table className="op-table w-full border-collapse text-sm" data-testid="data-table">
        <caption className="sr-only">{caption}</caption>
        <thead className="sticky top-0 bg-muted text-left">
          <tr>
            {columns.map((column) => (
              <th
                key={column.id}
                scope="col"
                className={cn(
                  "border-b border-border px-3 py-2 text-xs font-medium whitespace-nowrap text-muted-foreground",
                  column.align === "right" && "text-right",
                )}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              className="border-t border-border first:border-t-0 hover:bg-muted/60"
              data-testid="data-table-row"
            >
              {columns.map((column) => (
                <td
                  key={column.id}
                  className={cn(
                    "px-3 py-2 align-middle",
                    column.align === "right" && "text-right tabular-nums",
                  )}
                >
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
