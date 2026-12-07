import type { ContractError } from "@/components/table/list-state";

export interface ErrorStateProps {
  /** The contract error the service returned; absent when the service did not answer. */
  error?: ContractError;
}

/**
 * Shows the contract error's code, message and request id, as the service sent them, and nothing
 * from the request (SPEC 6.3). Without an error body it says the service did not answer.
 */
export function ErrorState({ error }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="op-tone-problem rounded-xl border border-[var(--tone-line)] bg-[var(--tone-bg)] px-4 py-3 text-sm"
      data-testid="error-state"
    >
      {error ? (
        <>
          <p className="font-medium text-problem-fg">
            <span className="font-mono" data-testid="error-code">
              {error.code}
            </span>
          </p>
          <p className="mt-1" data-testid="error-message">
            {error.message}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Request id <span className="font-mono">{error.request_id}</span>
          </p>
        </>
      ) : (
        <p data-testid="error-message">The service did not answer. Try again in a moment.</p>
      )}
    </div>
  );
}
