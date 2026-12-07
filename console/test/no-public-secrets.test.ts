// No console file names a key in a NEXT_PUBLIC_ variable, which Next inlines into the browser
// bundle (CLAUDE.md "Console rules"; WP4a edge case; SPEC_DECISIONS 63).
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { publicKeyNames } from "./public-secrets";

const CONSOLE_DIR = path.resolve(__dirname, "..");
const SKIPPED_DIRS = new Set(["node_modules", ".next", "coverage", "generated"]);
const TEXT_FILE = /\.(ts|tsx|mts|mjs|js|json|css|md)$|^\.env/;
// This file and the matcher spell out key-like names on purpose.
const SELF = new Set(["no-public-secrets.test.ts", "public-secrets.ts", "public-env-rule.test.ts"]);

async function consoleFiles(dir: string): Promise<string[]> {
  const files: string[] = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (!SKIPPED_DIRS.has(entry.name)) files.push(...(await consoleFiles(full)));
    } else if (
      TEXT_FILE.test(entry.name) &&
      !SELF.has(entry.name) &&
      entry.name !== "package-lock.json"
    ) {
      files.push(full);
    }
  }
  return files;
}

describe("NEXT_PUBLIC_ key names", () => {
  it("flags key-like public names and leaves public URLs alone", () => {
    expect(publicKeyNames("NEXT_PUBLIC_REGISTRY_API_KEY=x")).toEqual([
      "NEXT_PUBLIC_REGISTRY_API_KEY",
    ]);
    expect(publicKeyNames("process.env.next_public_session_secret")).toHaveLength(1);
    expect(publicKeyNames("NEXT_PUBLIC_OPERATOR_PASSWORD_HASH")).toHaveLength(1);
    expect(publicKeyNames("NEXT_PUBLIC_BANK_HARBOR_URL REGISTRY_API_KEY")).toEqual([]);
  });

  it("appear in no console file, env files included", async () => {
    const files = await consoleFiles(CONSOLE_DIR);
    expect(files.map((file) => path.relative(CONSOLE_DIR, file))).toContain("eslint.config.mjs");
    const found: string[] = [];
    for (const file of files) {
      for (const name of publicKeyNames(await readFile(file, "utf8"))) {
        found.push(`${path.relative(CONSOLE_DIR, file)}: ${name}`);
      }
    }
    expect(found).toEqual([]);
  });
});
