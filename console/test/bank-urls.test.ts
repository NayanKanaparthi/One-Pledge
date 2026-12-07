// The bank URLs inlined into the console point at the port each bank publishes in the stack
// (SPEC_DECISIONS 71).
import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { BANKS } from "@/config/banks";

import { BANK_URL_DEFAULTS } from "../next.config";

const COMPOSE = readFileSync(
  path.resolve(__dirname, "..", "..", "infra", "compose.services.yaml"),
  "utf8",
);

function serviceBlock(name: string): string {
  const start = COMPOSE.indexOf(`\n  ${name}:\n`);
  expect(start, name).toBeGreaterThan(0);
  const next = COMPOSE.slice(start + 1).search(/\n  [a-z0-9-]+:\n/);
  return COMPOSE.slice(start, next < 0 ? undefined : start + 1 + next);
}

describe("bank URLs", () => {
  const consoleBlock = serviceBlock("console");

  it.each(BANKS.map((bank) => [bank.code]))("%s: build arg, default and port agree", (code) => {
    const name = `NEXT_PUBLIC_BANK_${code}_URL`;
    const arg = new RegExp(`${name}: (http://127\\.0\\.0\\.1:(\\d+))\\n`).exec(consoleBlock);
    expect(arg, name).not.toBeNull();
    const published = /"127\.0\.0\.1:(\d+):\d+"/.exec(serviceBlock(`bank-${code.toLowerCase()}`));
    expect(arg?.[2]).toBe(published?.[1]);
    expect(BANK_URL_DEFAULTS[name as keyof typeof BANK_URL_DEFAULTS]).toBe(arg?.[1]);
    expect(BANKS.find((bank) => bank.code === code)?.baseUrl).toBe(arg?.[1]);
  });

  it("gives the console exactly the server routes' settings at run time, never the password", () => {
    // WP12 (SPEC_DECISIONS 106): the registry URL, the auditor key, the operator password's hash
    // and the session secret, for the server routes only; none is public and none is a build arg.
    const environment = /\n {4}environment:\n((?: {6}.*\n)+)/.exec(consoleBlock);
    expect(environment).not.toBeNull();
    const names = [...environment![1]!.matchAll(/^ {6}([A-Z0-9_]+):/gm)].map((m) => m[1]);
    expect(names).toEqual([
      "REGISTRY_URL",
      "REGISTRY_AUDITOR_API_KEY",
      "OPERATOR_PASSWORD_HASH",
      "CONSOLE_SESSION_SECRET",
    ]);
    expect(consoleBlock).not.toMatch(/\$\{OPERATOR_PASSWORD[:}]/);
    expect(consoleBlock).toContain("REGISTRY_AUDITOR_API_KEY: ${STACK_AUDITOR_API_KEY:?");
  });
});
