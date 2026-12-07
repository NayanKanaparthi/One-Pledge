// The signed-in client sends the token only to its own bank and reports a 401 (SPEC_DECISIONS 73).
import { describe, expect, it, vi } from "vitest";

import { bankByCode } from "@/config/banks";
import { createAuthedBankClient } from "@/lib/api/bank-client";

import { example, fakeFetch, json } from "./fake-bank";

const HARBOR = bankByCode("HARBOR")?.baseUrl ?? "";
const NORTHGATE = bankByCode("NORTHGATE")?.baseUrl ?? "";

describe("createAuthedBankClient", () => {
  it("uses the stack's bank URLs", () => {
    expect([HARBOR, NORTHGATE]).toEqual(["http://127.0.0.1:8101", "http://127.0.0.1:8102"]);
  });

  it("sends the bearer token to the session bank", async () => {
    const { requests, fetchImpl } = fakeFetch(() => json(example("me.response.json")));
    const client = createAuthedBankClient({
      baseUrl: HARBOR,
      token: "t-harbor",
      onUnauthorized: vi.fn(),
      fetchImpl,
    });
    const { data } = await client.GET("/v1/auth/me");
    expect(data?.user.role).toBe("ANALYST");
    expect(requests).toEqual([
      expect.objectContaining({
        url: "http://127.0.0.1:8101/v1/auth/me",
        authorization: "Bearer t-harbor",
      }),
    ]);
  });

  it("refuses a request for another bank before anything is sent", async () => {
    const { requests, fetchImpl } = fakeFetch(() => json(example("me.response.json")));
    const client = createAuthedBankClient({
      baseUrl: HARBOR,
      token: "t-harbor",
      onUnauthorized: vi.fn(),
      fetchImpl,
    });
    await expect(client.GET("/v1/auth/me", { baseUrl: NORTHGATE })).rejects.toThrow(
      "only sent to its own bank",
    );
    expect(requests).toEqual([]);
  });

  it("calls onUnauthorized on a 401 and not on a 403", async () => {
    const error = { error: { code: "UNAUTHENTICATED", message: "x", request_id: "r" } };
    let status = 401;
    const { fetchImpl } = fakeFetch(() => json(error, status));
    const onUnauthorized = vi.fn();
    const client = createAuthedBankClient({
      baseUrl: HARBOR,
      token: "expired",
      onUnauthorized,
      fetchImpl,
    });
    await client.GET("/v1/auth/me");
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    status = 403;
    await client.GET("/v1/facilities");
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it("keeps two tabs apart: each calls its own port with its own token", async () => {
    const { requests, fetchImpl } = fakeFetch(() => json(example("me.response.json")));
    const tabA = createAuthedBankClient({
      baseUrl: HARBOR,
      token: "t-harbor",
      onUnauthorized: vi.fn(),
      fetchImpl,
    });
    const tabB = createAuthedBankClient({
      baseUrl: NORTHGATE,
      token: "t-northgate",
      onUnauthorized: vi.fn(),
      fetchImpl,
    });
    await Promise.all([tabA.GET("/v1/auth/me"), tabB.GET("/v1/auth/me")]);
    const seen = requests.map((r) => [new URL(r.url).port, r.authorization]).sort();
    expect(seen).toEqual([
      ["8101", "Bearer t-harbor"],
      ["8102", "Bearer t-northgate"],
    ]);
  });
});
