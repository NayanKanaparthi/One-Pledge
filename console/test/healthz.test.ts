// The console's health page answers 200 with no login and no cache (SPEC 4.3; SPEC_DECISIONS 67).
import { describe, expect, it } from "vitest";

import { GET, dynamic } from "@/app/healthz/route";

describe("GET /healthz", () => {
  it("answers 200 with the service status, uncached, without any cookie or header", async () => {
    const response = GET();

    expect(response.status).toBe(200);
    expect(response.headers.get("Content-Type")).toContain("application/json");
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    expect(await response.json()).toEqual({ status: "ok", service: "console" });
  });

  it("is rendered on every request, never at build time", () => {
    expect(dynamic).toBe("force-dynamic");
  });
});
