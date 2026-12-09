export interface LoadingStateProps {
  /** What is loading, for example "loans". */
  what: string;
}

/** Shown while a request is in flight: a slow shimmer. Screen readers hear it through the status role. */
export function LoadingState({ what }: LoadingStateProps) {
  return (
    <div
      role="status"
      className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-4"
      data-testid="loading-state"
    >
      <span className="sr-only">Loading {what}</span>
      <span className="op-skel h-3 w-[70%]" aria-hidden="true" />
      <span className="op-skel h-3 w-1/2" aria-hidden="true" />
      <span className="op-skel h-3 w-[60%]" aria-hidden="true" />
    </div>
  );
}
