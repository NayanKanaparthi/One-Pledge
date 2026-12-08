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
      className="flex flex-col gap-1 rounded-lg border border-[#f4cbc6] bg-bad-bg px-3.5 py-3 text-sm leading-5"
      data-testid="error-state"
    >
      {error ? (
        <>
          <p className="font-mono font-semibold text-bad" data-testid="error-code">
            {error.code}
          </p>
          <p data-testid="error-message">{error.message}</p>
          <p className="text-[13px] text-neu">
            Request id <span className="font-mono">{error.request_id}</span>
          </p>
        </>
      ) : (
        <p data-testid="error-message">The service did not answer. Try again in a moment.</p>
      )}
    </div>
  );
}
