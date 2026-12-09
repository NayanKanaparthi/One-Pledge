// No console file, and no Compose file of the stack, names a key in a NEXT_PUBLIC_ variable, which
// Next inlines into the browser bundle (CLAUDE.md "Console rules"; WP4a edge case; SPEC_DECISIONS 63).
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { isScannedConsoleFile, isScannedInfraFile, publicKeyNames } from "./public-secrets";

const CONSOLE_DIR = path.resolve(__dirname, "..");
const INFRA_DIR = path.resolve(CONSOLE_DIR, "..", "infra");
const SKIPPED_DIRS = new Set(["node_modules", ".next", "coverage", "generated"]);
// These files spell out key-like names on purpose.
const SELF = new Set(["no-public-secrets.test.ts", "public-secrets.ts", "public-env-rule.test.ts"]);

async function consoleFiles(dir: string): Promise<string[]> {
  const files: string[] = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (!SKIPPED_DIRS.has(entry.name)) files.push(...(await consoleFiles(full)));
    } else if (isScannedConsoleFile(entry.name) && !SELF.has(entry.name)) {
      files.push(full);
    }
  }
  return files;
}

async function scannedFiles(): Promise<string[]> {
  const infra = (await readdir(INFRA_DIR, { withFileTypes: true }))
    .filter((entry) => entry.isFile() && isScannedInfraFile(entry.name))
    .map((entry) => path.join(INFRA_DIR, entry.name));
  return [...(await consoleFiles(CONSOLE_DIR)), ...infra];
}

describe("NEXT_PUBLIC_ key names", () => {
  it("flags key-like public names and leaves public URLs alone", () => {
    expect(publicKeyNames("NEXT_PUBLIC_REGISTRY_API_KEY=x")).toEqual([
      "NEXT_PUBLIC_REGISTRY_API_KEY",
    ]);
    expect(publicKeyNames("process.env.next_public_session_secret")).toHaveLength(1);
    expect(publicKeyNames("ARG NEXT_PUBLIC_OPERATOR_PASSWORD")).toHaveLength(1);
    expect(publicKeyNames("NEXT_PUBLIC_BANK_TOKEN: x")).toHaveLength(1);
    expect(publicKeyNames("NEXT_PUBLIC_BANK_HARBOR_URL REGISTRY_API_KEY")).toEqual([]);
  });

  it("reads the console's Dockerfile, YAML, shell, .npmrc and env files, and the stack's Compose files", () => {
    for (const name of [
      "Dockerfile",
      "Dockerfile.dev",
      "ci.yaml",
      "ci.yml",
      "start.sh",
      ".npmrc",
      ".env",
      ".env.local",
      "next.config.ts",
      "page.jsx",
      "eslint.config.mjs",
    ]) {
      expect(isScannedConsoleFile(name), name).toBe(true);
    }
    expect(isScannedConsoleFile("package-lock.json")).toBe(false);
    expect(isScannedConsoleFile("logo.png")).toBe(false);
    expect(isScannedInfraFile("compose.yaml")).toBe(true);
    expect(isScannedInfraFile("compose.services.yaml")).toBe(true);
    expect(isScannedInfraFile("README.md")).toBe(false);
  });

  it("appear in no scanned file", async () => {
    const files = (await scannedFiles()).map((file) =>
      path.relative(path.dirname(CONSOLE_DIR), file),
    );
    for (const expected of [
      "console/eslint.config.mjs",
      "console/Dockerfile",
      "console/.npmrc",
      "infra/compose.yaml",
      "infra/compose.services.yaml",
    ]) {
      expect(files).toContain(expected);
    }
    const found: string[] = [];
    for (const file of files) {
      const text = await readFile(path.join(path.dirname(CONSOLE_DIR), file), "utf8");
      for (const name of publicKeyNames(text)) found.push(`${file}: ${name}`);
    }
    expect(found).toEqual([]);
  });
});
