// The generated client calls the contract path and returns the contract's body (SPEC 6.1;
// SPEC_DECISIONS 14, 15). The response is the contract example, read in place.
import { readFile } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { createBankClient } from "@/lib/api/bank-client";

const EXAMPLES = path.resolve(__dirname, "..", "..", "contracts", "examples", "bank_agent");

function jsonResponse(body: string, status: number): Response {
  return new Response(body, { status, headers: { "Content-Type": "application/json" } });
}

describe("createBankClient", () => {
  it("calls GET /v1/facilities on its bank and returns the typed body", async () => {
    const body = await readFile(path.join(EXAMPLES, "facilities.response.json"), "utf8");
    const requests: Request[] = [];
    const fakeFetch = async (input: RequestInfo | URL): Promise<Response> => {
      requests.push(input as Request);
      return jsonResponse(body, 200);
    };
    const client = createBankClient("http://localhost:8101", fakeFetch as typeof fetch);

    const { data, error } = await client.GET("/v1/facilities");

    expect(error).toBeUndefined();
    expect(requests).toHaveLength(1);
    expect(requests[0]?.method).toBe("GET");
    expect(requests[0]?.url).toBe("http://localhost:8101/v1/facilities");
    expect(data).toEqual(JSON.parse(body));
    expect(data?.items.length).toBeGreaterThan(0);
  });

  it("returns the contract error body on a 401", async () => {
    const body = await readFile(
      path.join(EXAMPLES, "login.error.invalid_credentials.json"),
      "utf8",
    );
    const fakeFetch = async (): Promise<Response> => jsonResponse(body, 401);
    const client = createBankClient("http://localhost:8102", fakeFetch as typeof fetch);

    const { data, error, response } = await client.POST("/v1/auth/login", {
      body: { email: "analyst@northgate.example", password: "wrong" },
    });

    expect(data).toBeUndefined();
    expect(response.status).toBe(401);
    expect(error?.error.code).toBe("INVALID_CREDENTIALS");
  });
});
