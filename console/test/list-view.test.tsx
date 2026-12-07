// The shared list views show what the service returned in each state (SPEC 6.3; SPEC_DECISIONS 15,
// 66). The loans page and the error body are the contract examples, read in place.
import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { Column } from "@/components/table/data-table";
import type { ContractError, ListPage, ListState } from "@/components/table/list-state";
import { ListView } from "@/components/table/list-view";
import type { components } from "@/generated/bank_agent";

type Loan = components["schemas"]["Loan"];
type LoanPage = components["schemas"]["LoanPage"];
type ErrorResponse = components["schemas"]["ErrorResponse"];

const EXAMPLES = path.resolve(__dirname, "..", "..", "contracts", "examples", "bank_agent");
const readExample = <T,>(name: string): T =>
  JSON.parse(readFileSync(path.join(EXAMPLES, name), "utf8")) as T;

const loans: LoanPage = readExample("loans.response.json");
const invalidCredentials: ErrorResponse = readExample("login.error.invalid_credentials.json");

const COLUMNS: readonly Column<Loan>[] = [
  { id: "loan", header: "Loan number", cell: (loan) => loan.lender_loan_number },
  { id: "state", header: "State", cell: (loan) => loan.state },
  { id: "alerts", header: "Open alerts", cell: (loan) => loan.open_alert_count, align: "right" },
  { id: "id", header: "Loan id", cell: (loan) => loan.loan_id },
];

function renderList(state: ListState<Loan>, onOffsetChange = vi.fn()) {
  render(
    <ListView
      state={state}
      caption="Loans"
      columns={COLUMNS}
      rowKey={(loan) => loan.loan_id}
      emptyMessage="This bank has no loans yet."
      onOffsetChange={onOffsetChange}
    />,
  );
  return onOffsetChange;
}

describe("ListView with contracts/examples/bank_agent/loans.response.json", () => {
  it("puts the table in a keyboard-focusable region named after the caption (SPEC_DECISIONS 115)", () => {
    renderList({ status: "ready", page: loans });

    const region = screen.getByRole("region", { name: "Loans table" });
    expect(region.tabIndex).toBe(0);
    expect(within(region).getByRole("table", { name: "Loans" })).toBeTruthy();
  });

  it("renders one row per item with the contract's values and the total", () => {
    renderList({ status: "ready", page: loans });

    const table = screen.getByRole("table", { name: "Loans" });
    const headers = within(table)
      .getAllByRole("columnheader")
      .map((cell) => cell.textContent);
    expect(headers).toEqual(["Loan number", "State", "Open alerts", "Loan id"]);

    const rows = within(table).getAllByTestId("data-table-row");
    expect(rows).toHaveLength(loans.items.length);
    loans.items.forEach((loan, index) => {
      const cells = within(rows[index]!)
        .getAllByRole("cell")
        .map((cell) => cell.textContent);
      expect(cells).toEqual([
        loan.lender_loan_number,
        loan.state,
        String(loan.open_alert_count),
        loan.loan_id,
      ]);
    });
    expect(screen.getByTestId("list-total")).toHaveTextContent(String(loans.total));
    expect(screen.getByTestId("pager-range")).toHaveTextContent(
      `Rows 1 to ${loans.items.length} of ${loans.total}`,
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("disables both page buttons when every row fits on one page", () => {
    renderList({ status: "ready", page: loans });
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });
});

describe("ListView paging", () => {
  const first = loans.items[0]!;
  const middle: ListPage<Loan> = { items: [first], total: 3, limit: 1, offset: 1 };

  it("reports the next and previous offsets and leaves fetching to the caller", () => {
    const onOffsetChange = renderList({ status: "ready", page: middle });
    expect(screen.getByTestId("pager-range")).toHaveTextContent("Rows 2 to 2 of 3");

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(onOffsetChange.mock.calls).toEqual([[2], [0]]);
  });

  it("disables Next on the last page", () => {
    renderList({ status: "ready", page: { ...middle, offset: 2 } });
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
  });
});

describe("ListView states", () => {
  it("shows the loading status and no table while the request is in flight", () => {
    renderList({ status: "loading" });
    expect(screen.getByRole("status")).toHaveTextContent("Loading loans");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows the empty sentence and no table when the service returned no rows", () => {
    renderList({ status: "ready", page: { items: [], total: 0, limit: 50, offset: 0 } });
    expect(screen.getByTestId("empty-state")).toHaveTextContent("This bank has no loans yet.");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.queryByTestId("pager-range")).not.toBeInTheDocument();
  });

  it("keeps the pager on an empty page past the end, so the person can go back", () => {
    const onOffsetChange = renderList({
      status: "ready",
      page: { items: [], total: 3, limit: 50, offset: 50 },
    });
    expect(screen.getByTestId("empty-state")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(onOffsetChange).toHaveBeenCalledWith(0);
  });

  it("shows the contract error's code, message and request id, and no table", () => {
    const error: ContractError = invalidCredentials.error;
    renderList({ status: "error", error });

    const alert = screen.getByRole("alert");
    expect(within(alert).getByTestId("error-code")).toHaveTextContent(error.code);
    expect(within(alert).getByTestId("error-message")).toHaveTextContent(error.message);
    expect(alert).toHaveTextContent(error.request_id);
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("says the service did not answer when there is no error body", () => {
    renderList({ status: "error" });
    expect(screen.getByRole("alert")).toHaveTextContent("The service did not answer.");
    expect(screen.queryByTestId("error-code")).not.toBeInTheDocument();
  });
});
