// The ESLint rule of eslint.config.mjs keeps network calls in src/lib/api/, where the clients typed
// by the generated contract types are made (SPEC_DECISIONS 14, 69).
import { readdir } from "node:fs/promises";
import path from "node:path";

import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const CONSOLE_DIR = path.resolve(__dirname, "..");
const eslint = new ESLint({ cwd: CONSOLE_DIR });
const RULES = ["no-restricted-globals", "no-restricted-properties", "no-restricted-imports"];
const FEATURE_PROBE = path.join(CONSOLE_DIR, "src", "features", "loans", "probe.tsx");
const API_PROBE = path.join(CONSOLE_DIR, "src", "lib", "api", "probe.ts");

async function networkMessages(code: string, filePath: string): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? [])
    .filter((message) => message.ruleId !== null && RULES.includes(message.ruleId))
    .map((message) => message.message);
}

const BANNED: Record<string, string> = {
  "global fetch": 'export const r = fetch("http://localhost:8101/v1/loans");\n',
  "window.fetch": 'export const r = window.fetch("http://localhost:8101/v1/loans");\n',
  "globalThis.fetch": 'export const r = globalThis.fetch("http://localhost:8400/v1/integrity");\n',
  XMLHttpRequest: "export const x = new XMLHttpRequest();\n",
  EventSource: 'export const e = new EventSource("http://localhost:8101/v1/tapes");\n',
  "navigator.sendBeacon": 'export const b = navigator.sendBeacon("http://localhost:8101", "");\n',
  "openapi-fetch import":
    'import createClient from "openapi-fetch";\nexport const c = createClient({});\n',
  "axios import": 'import axios from "axios";\nexport const a = axios;\n',
  "node:https import": 'import https from "node:https";\nexport const h = https;\n',
};

describe("no direct network call outside src/lib/api/", () => {
  for (const [name, code] of Object.entries(BANNED)) {
    it(`reports ${name} in a feature file`, async () => {
      const messages = await networkMessages(code, FEATURE_PROBE);
      expect(messages).toHaveLength(1);
      expect(messages[0]).toContain("typed client in src/lib/api/");
    });
  }

  it("allows fetch and openapi-fetch inside src/lib/api/", async () => {
    expect(await networkMessages(BANNED["global fetch"] ?? "", API_PROBE)).toEqual([]);
    expect(await networkMessages(BANNED["openapi-fetch import"] ?? "", API_PROBE)).toEqual([]);
  });

  it("allows a feature to use the typed client", async () => {
    const code =
      'import { createBankClient } from "@/lib/api/bank-client";\n' +
      'export const loans = createBankClient("http://localhost:8101").GET("/v1/loans");\n';
    expect(await networkMessages(code, FEATURE_PROBE)).toEqual([]);
  });

  it("finds no violation in the console's own src/ files", async () => {
    const entries = await readdir(path.join(CONSOLE_DIR, "src"), {
      recursive: true,
      withFileTypes: true,
    });
    const files = entries
      .filter((entry) => entry.isFile() && /\.tsx?$/.test(entry.name))
      .map((entry) => path.join(entry.parentPath, entry.name))
      .filter((file) => !file.includes(`${path.sep}generated${path.sep}`));
    expect(files.length).toBeGreaterThan(5);
    const results = await eslint.lintFiles(files);
    const hits = results.flatMap((result) =>
      result.messages
        .filter((message) => message.ruleId !== null && RULES.includes(message.ruleId))
        .map((message) => `${result.filePath}: ${message.message}`),
    );
    expect(hits).toEqual([]);
  });
});
