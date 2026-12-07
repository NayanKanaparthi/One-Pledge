export interface LoadingStateProps {
  /** What is loading, for example "loans". */
  what: string;
}

/** Shown while a request is in flight. Screen readers hear it through the status role. */
export function LoadingState({ what }: LoadingStateProps) {
  return (
    <p
      role="status"
      className="flex items-center gap-2 py-6 text-sm text-muted-foreground"
      data-testid="loading-state"
    >
      Loading {what}
    </p>
  );
}
