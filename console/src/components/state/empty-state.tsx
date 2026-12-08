export interface EmptyStateProps {
  /** The sentence to show, for example "This bank has no loans yet." */
  message: string;
}

/** Shown when the service answered with no rows: one plain sentence. */
export function EmptyState({ message }: EmptyStateProps) {
  return (
    <div
      className="rounded-lg border border-dashed border-line-strong bg-surface p-4 text-center text-sm leading-5 text-neu"
      data-testid="empty-state"
    >
      <p>{message}</p>
    </div>
  );
}
