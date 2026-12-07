import type { components as BankComponents } from "@/generated/bank_agent";
import type { components as RegistryComponents } from "@/generated/registry";

/**
 * The error object of a contract error response: `code`, `message` and `request_id`. Messages are
 * fixed sentences per code and never echo a submitted value (bank_agent.yaml "Conventions").
 */
export type ContractError =
  | BankComponents["schemas"]["ErrorResponse"]["error"]
  | RegistryComponents["schemas"]["ErrorResponse"]["error"];

/** One page of a contract list: `{items, total, limit, offset}` (bank_agent.yaml "Conventions"). */
export interface ListPage<Row> {
  items: readonly Row[];
  total: number;
  limit: number;
  offset: number;
}

/**
 * What a list screen has to show. A feature's data hook produces it from the generated client; the
 * list view only displays it (SPEC 6.3; SPEC_DECISIONS 66). An error without `error` means the
 * service did not answer.
 */
export type ListState<Row> =
  | { status: "loading" }
  | { status: "error"; error?: ContractError }
  | { status: "ready"; page: ListPage<Row> };
