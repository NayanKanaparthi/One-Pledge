// The ESLint rule of eslint.config.mjs reports a key in a NEXT_PUBLIC_ variable and nothing else
// (SPEC_DECISIONS 63).
import path from "node:path";

import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const CONSOLE_DIR = path.resolve(__dirname, "..");
const eslint = new ESLint({ cwd: CONSOLE_DIR });

async function restricted(
  code: string,
  filePath = path.join(CONSOLE_DIR, "src", "rule-probe.ts"),
): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? [])
    .filter((message) => message.ruleId === "no-restricted-syntax")
    .map((message) => message.message);
}

describe("no key in a NEXT_PUBLIC_ variable", () => {
  it("reports dot access to a key-like public name", async () => {
    const messages = await restricted(
      "export const k = process.env.NEXT_PUBLIC_REGISTRY_API_KEY;\n",
    );
    expect(messages).toHaveLength(1);
    expect(messages[0]).toContain("No key in a NEXT_PUBLIC_ variable");
  });

  it("reports bracket access to a key-like public name", async () => {
    const messages = await restricted(
      'export const k = process.env["NEXT_PUBLIC_SESSION_SECRET"];\n',
    );
    expect(messages).toHaveLength(1);
  });

  // The network block of eslint.config.mjs sets its own no-restricted-syntax for src/ outside
  // src/lib/api/, so it must repeat the key selectors; this fails if it drops them.
  it("reports a key-like public name in feature files of every type and in src/lib/api/", async () => {
    for (const file of [
      "features/loans/probe.tsx",
      "features/loans/probe.mjs",
      "lib/api/probe.ts",
    ]) {
      const messages = await restricted(
        "export const k = process.env.NEXT_PUBLIC_REGISTRY_API_KEY;\n",
        path.join(CONSOLE_DIR, "src", file),
      );
      expect(messages).toEqual([expect.stringContaining("No key in a NEXT_PUBLIC_ variable")]);
    }
  });

  it("allows a public URL and a server-only key", async () => {
    expect(await restricted("export const u = process.env.NEXT_PUBLIC_BANK_HARBOR_URL;\n")).toEqual(
      [],
    );
    expect(await restricted("export const k = process.env.REGISTRY_API_KEY;\n")).toEqual([]);
  });
});
