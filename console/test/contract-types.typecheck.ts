// Checked by `npm run typecheck`, never run. It shows that the generated types follow the YAML:
// each @ts-expect-error line uses a path, field or value the contract does not have. If the contract
// gained it, the directive would be unused and tsc would fail; if a used field left the contract, the
// lines without a directive would fail (SPEC 6.1; SPEC_DECISIONS 14, 62).
import createClient from "openapi-fetch";

import type { components as bank, paths as bankPaths } from "@/generated/bank_agent";
import type { paths as registryPaths } from "@/generated/registry";
import { createBankClient } from "@/lib/api/bank-client";

type Loan = bank["schemas"]["Loan"];
type Equal<A, B> =
  (<T>() => T extends A ? 1 : 2) extends <T>() => T extends B ? 1 : 2 ? true : false;
function assertType<T extends true>(): T | undefined {
  return undefined;
}

// Fields and enums the screens rely on exist with the contract's types.
assertType<Equal<Loan["state"], "PENDING" | "HELD_LOCAL" | "LOCKED" | "CONFLICT" | "RELEASED">>();
assertType<Equal<Loan["open_alert_count"], number>>();
assertType<Equal<bank["schemas"]["Alert"]["role"], "HOLDER" | "CLAIMANT">>();

export async function bankCalls(): Promise<void> {
  const client = createBankClient("http://localhost:8101");

  const { data } = await client.GET("/v1/loans", { params: { query: { limit: 10, offset: 0 } } });
  if (data) {
    const total: number = data.total;
    const first: Loan | undefined = data.items[0];
    void total;
    // @ts-expect-error Loan has no field "lender_name" in bank_agent.yaml.
    void first?.lender_name;
  }

  // @ts-expect-error bank_agent.yaml has no path /v1/loans/export.
  await client.GET("/v1/loans/export");

  // @ts-expect-error LoginRequest requires "password".
  await client.POST("/v1/auth/login", { body: { email: "analyst@harbor.example" } });

  // @ts-expect-error The loan state filter takes LoanState values only.
  await client.GET("/v1/loans", { params: { query: { state: "UNKNOWN" } } });
}

export async function registryCalls(): Promise<void> {
  const registry = createClient<registryPaths>({ baseUrl: "http://registry:8400" });

  const { data } = await registry.GET("/v1/ledger/events", {
    params: { query: { view: "headers", after_seq: 0, limit: 1000 } },
  });
  const head: number | undefined = data?.head_seq;
  void head;

  // @ts-expect-error The view parameter is "headers" or "full" only.
  await registry.GET("/v1/ledger/events", { params: { query: { view: "everything" } } });
}

export type BankPaths = bankPaths;
