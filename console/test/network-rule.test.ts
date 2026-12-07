// The ESLint rule of eslint.config.mjs keeps network calls in src/lib/api/, where the clients typed
// by the generated contract types are made (SPEC_DECISIONS 14, 69).
import { readdir } from "node:fs/promises";
import path from "node:path";

import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const CONSOLE_DIR = path.resolve(__dirname, "..");
const eslint = new ESLint({ cwd: CONSOLE_DIR });
const RULES = [
  "no-restricted-globals",
  "no-restricted-properties",
  "no-restricted-imports",
  "no-restricted-syntax",
];
const FEATURE_DIR = path.join(CONSOLE_DIR, "src", "features", "loans");
const FEATURE_PROBE = path.join(FEATURE_DIR, "probe.tsx");
const API_PROBE = path.join(CONSOLE_DIR, "src", "lib", "api", "probe.ts");
const NETWORK = "typed client in src/lib/api/";
const COMPUTED = "Name the module as a plain string";

async function networkMessages(code: string, filePath: string): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? [])
    .filter((message) => message.ruleId !== null && RULES.includes(message.ruleId))
    .map((message) => message.message);
}

const BANNED: Record<string, string> = {
  "global fetch": 'export const r = fetch("http://localhost:8101/v1/loans");\n',
  "global XMLHttpRequest": "export const x = new XMLHttpRequest();\n",
  "global EventSource": 'export const e = new EventSource("http://localhost:8101/v1/tapes");\n',
  "global WebSocket": 'export const w = new WebSocket("ws://localhost:8101");\n',
  "navigator.sendBeacon": 'export const b = navigator.sendBeacon("http://localhost:8101", "");\n',
  "fetch taken from window by destructuring": "const { fetch: f } = window;\nexport const r = f;\n",
  'window["fetch"]': 'export const r = window["fetch"]("http://localhost:8101");\n',
  "openapi-fetch import":
    'import createClient from "openapi-fetch";\nexport const c = createClient({});\n',
  "openapi-fetch subpath import":
    'import createClient from "openapi-fetch/dist/index.js";\nexport const c = createClient({});\n',
  "re-export of a network module": 'export { default } from "ky";\n',
  "axios import": 'import axios from "axios";\nexport const a = axios;\n',
  "axios subpath import": 'import a from "axios/lib/adapters/http.js";\nexport const x = a;\n',
  "node:https import": 'import https from "node:https";\nexport const h = https;\n',
  "node:http2 import": 'import http2 from "node:http2";\nexport const h = http2;\n',
  "node:net import": 'import net from "node:net";\nexport const n = net;\n',
  "bare net import": 'import { connect } from "net";\nexport const n = connect;\n',
  "node:tls import": 'import tls from "node:tls";\nexport const t = tls;\n',
  "dynamic import of openapi-fetch": 'export const m = import("openapi-fetch");\n',
  "dynamic import of a subpath": 'export const m = import("openapi-fetch/dist/index.js");\n',
  "dynamic import of node:net": 'export const m = import("node:net");\n',
  "require of axios": 'export const a = require("axios");\n',
};

// window, globalThis and self, each with every network global.
for (const object of ["window", "globalThis", "self"]) {
  BANNED[`${object}.fetch`] = `export const r = ${object}.fetch("http://localhost:8101");\n`;
  BANNED[`${object}.XMLHttpRequest`] = `export const x = new ${object}.XMLHttpRequest();\n`;
  BANNED[`${object}.WebSocket`] = `export const w = new ${object}.WebSocket("ws://localhost");\n`;
  BANNED[`${object}.EventSource`] =
    `export const e = new ${object}.EventSource("http://localhost:8101");\n`;
}

const COMPUTED_CASES: Record<string, string> = {
  "dynamic import of a variable": 'const name = "openapi-fetch";\nexport const m = import(name);\n',
  "dynamic import of a template literal": "export const m = import(`openapi-fetch`);\n",
  "require of a variable": 'const name = "axios";\nexport const a = require(name);\n',
};

describe("no direct network call outside src/lib/api/", () => {
  for (const [name, code] of Object.entries(BANNED)) {
    it(`reports ${name} in a feature file`, async () => {
      const messages = await networkMessages(code, FEATURE_PROBE);
      expect(messages).toHaveLength(1);
      expect(messages[0]).toContain(NETWORK);
    });
  }

  for (const [name, code] of Object.entries(COMPUTED_CASES)) {
    it(`reports ${name}, which lint cannot check`, async () => {
      const messages = await networkMessages(code, FEATURE_PROBE);
      expect(messages).toHaveLength(1);
      expect(messages[0]).toContain(COMPUTED);
    });
  }

  for (const extension of ["js", "jsx", "mjs", "cjs", "ts", "mts"]) {
    it(`applies to .${extension} files in src/`, async () => {
      const probe = path.join(FEATURE_DIR, `probe.${extension}`);
      for (const name of ["global WebSocket", "globalThis.fetch", "axios subpath import"]) {
        expect(await networkMessages(BANNED[name] ?? "", probe)).toHaveLength(1);
      }
    });
  }

  it("allows fetch, openapi-fetch and its dynamic import inside src/lib/api/", async () => {
    for (const name of [
      "global fetch",
      "openapi-fetch import",
      "dynamic import of openapi-fetch",
    ]) {
      expect(await networkMessages(BANNED[name] ?? "", API_PROBE)).toEqual([]);
    }
  });

  it("allows a feature to use the typed client and a plain dynamic import", async () => {
    const code =
      'import { createBankClient } from "@/lib/api/bank-client";\n' +
      'export const loans = createBankClient("http://localhost:8101").GET("/v1/loans");\n' +
      'export const page = import("@/components/table/list-view");\n';
    expect(await networkMessages(code, FEATURE_PROBE)).toEqual([]);
  });

  it("does not flag a module whose name only starts like a network module", async () => {
    const code = 'import kyber from "kyber-crypto";\nexport const k = kyber;\n';
    expect(await networkMessages(code, FEATURE_PROBE)).toEqual([]);
  });

  it("finds no violation in the console's own src/ files", async () => {
    const entries = await readdir(path.join(CONSOLE_DIR, "src"), {
      recursive: true,
      withFileTypes: true,
    });
    const files = entries
      .filter((entry) => entry.isFile() && /\.(ts|tsx|mts|cts|js|jsx|mjs|cjs)$/.test(entry.name))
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
