export interface EmptyStateProps {
  /** The sentence to show, for example "This bank has no loans yet." */
  message: string;
}

/** Shown when the service answered with no rows. */
export function EmptyState({ message }: EmptyStateProps) {
  return (
    <div
      className="rounded-md border border-dashed border-border px-4 py-8 text-center text-sm text-muted-foreground"
      data-testid="empty-state"
    >
      <p>{message}</p>
    </div>
  );
}
