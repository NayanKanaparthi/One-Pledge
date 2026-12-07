// The loans chosen for a release, as the bank returned them, each with a Remove button
// (SPEC_DECISIONS 97). It only reports clicks.
import type { Column } from "@/components/table/data-table";
import { DataTable } from "@/components/table/data-table";

import type { Loan } from "./use-loans";

export function SelectedLoans({
  loans,
  onRemove,
}: {
  loans: readonly Loan[];
  onRemove: (loanId: string) => void;
}) {
  if (loans.length === 0) {
    return (
      <p className="text-sm text-muted-foreground" data-testid="selected-empty">
        No loan selected. Tick loans in the table or the search results.
      </p>
    );
  }
  const columns: readonly Column<Loan>[] = [
    {
      id: "loan",
      header: "Loan",
      cell: (l) => <span className="font-mono text-xs">{l.loan_id}</span>,
    },
    { id: "number", header: "Lender loan number", cell: (l) => l.lender_loan_number },
    { id: "vin", header: "VIN", cell: (l) => <span className="font-mono text-xs">{l.vin}</span> },
    { id: "state", header: "State", cell: (l) => l.state },
    {
      id: "remove",
      header: "Remove",
      cell: (l) => (
        <button
          type="button"
          className="text-sm underline"
          aria-label={`Remove loan ${l.loan_id}`}
          data-testid="selected-remove"
          onClick={() => onRemove(l.loan_id)}
        >
          Remove
        </button>
      ),
    },
  ];
  return (
    <div
      className="max-h-72 overflow-y-auto"
      tabIndex={0}
      role="region"
      aria-label="Selected loans"
      data-testid="selected-loans"
    >
      <DataTable
        caption="Selected loans"
        columns={columns}
        rows={loans}
        rowKey={(l) => l.loan_id}
      />
    </div>
  );
}
