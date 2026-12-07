export interface PagerProps {
  /** `limit`, `offset` and `total` of the page the service returned. */
  limit: number;
  offset: number;
  total: number;
  /** Reports the offset of the page the person asked for; the feature's hook fetches it. */
  onOffsetChange: (offset: number) => void;
}

const BUTTON =
  "rounded-md border border-border px-3 py-1.5 text-sm font-medium hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-ring";

/** The rows shown out of `total`, with Previous and Next (SPEC 6.3: contract paging, show total). */
export function Pager({ limit, offset, total, onOffsetChange }: PagerProps) {
  const first = total === 0 ? 0 : offset + 1;
  const last = Math.min(offset + limit, total);
  const hasPrevious = offset > 0;
  const hasNext = offset + limit < total;

  return (
    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-sm">
      <p className="text-muted-foreground" data-testid="pager-range">
        Rows {first} to {last} of <span data-testid="list-total">{total}</span>
      </p>
      <div className="flex gap-2">
        <button
          type="button"
          className={BUTTON}
          disabled={!hasPrevious}
          onClick={() => onOffsetChange(Math.max(offset - limit, 0))}
        >
          Previous
        </button>
        <button
          type="button"
          className={BUTTON}
          disabled={!hasNext}
          onClick={() => onOffsetChange(offset + limit)}
        >
          Next
        </button>
      </div>
    </div>
  );
}
