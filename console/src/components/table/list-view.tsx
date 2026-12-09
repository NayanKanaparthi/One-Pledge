import type { Key } from "react";

import { EmptyState } from "@/components/state/empty-state";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { type Column, DataTable, type RowLook } from "@/components/table/data-table";
import type { ListState } from "@/components/table/list-state";
import { Pager } from "@/components/table/pager";

export interface ListViewProps<Row> {
  state: ListState<Row>;
  /** The table caption and the loading text, for example "Loans". */
  caption: string;
  columns: readonly Column<Row>[];
  rowKey: (row: Row) => Key;
  /** The sentence shown when the page has no rows. */
  emptyMessage: string;
  /** Reports the offset of the page asked for. Without it the list has no pager (one page only). */
  onOffsetChange?: (offset: number) => void;
  rowLook?: (row: Row) => RowLook;
}

/**
 * Picks the view for a list's state (SPEC 6.3; SPEC_DECISIONS 66): loading, the contract error,
 * the empty sentence, or the table with its pager. The total and paging come from the service.
 */
export function ListView<Row>({
  state,
  caption,
  columns,
  rowKey,
  emptyMessage,
  onOffsetChange,
  rowLook,
}: ListViewProps<Row>) {
  if (state.status === "loading") {
    return <LoadingState what={caption.toLowerCase()} />;
  }
  if (state.status === "error") {
    return <ErrorState error={state.error} />;
  }
  const { page } = state;
  if (page.items.length === 0) {
    return (
      <div>
        <EmptyState message={emptyMessage} />
        {onOffsetChange && page.total > 0 ? (
          <Pager
            limit={page.limit}
            offset={page.offset}
            total={page.total}
            onOffsetChange={onOffsetChange}
          />
        ) : null}
      </div>
    );
  }
  return (
    <div>
      <DataTable
        caption={caption}
        columns={columns}
        rows={page.items}
        rowKey={rowKey}
        rowLook={rowLook}
      />
      {onOffsetChange ? (
        <Pager
          limit={page.limit}
          offset={page.offset}
          total={page.total}
          onOffsetChange={onOffsetChange}
        />
      ) : null}
    </div>
  );
}
