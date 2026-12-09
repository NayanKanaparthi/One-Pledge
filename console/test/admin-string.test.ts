// Only roles.ts says what ADMIN sees, so who the auditor is changes in one file (SPEC_DECISIONS 10).
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

import { describe, expect, it } from "vitest";

const SRC = path.resolve(__dirname, "..", "src");
const ALLOWED = new Set([path.join(SRC, "config", "roles.ts")]);

function filesNaming(word: string, files: Record<string, string>): string[] {
  return Object.entries(files)
    .filter(([file, text]) => !ALLOWED.has(file) && text.includes(word))
    .map(([file]) => path.relative(SRC, file));
}

async function sourceFiles(): Promise<Record<string, string>> {
  const entries = await readdir(SRC, { recursive: true, withFileTypes: true });
  const files: Record<string, string> = {};
  for (const entry of entries) {
    const full = path.join(entry.parentPath, entry.name);
    if (!entry.isFile() || !/\.(ts|tsx|mts|cts|js|jsx|mjs|cjs)$/.test(entry.name)) continue;
    if (full.startsWith(path.join(SRC, "generated") + path.sep)) continue;
    files[full] = await readFile(full, "utf8");
  }
  return files;
}

describe("the string ADMIN", () => {
  it("is caught in any file other than roles.ts", () => {
    const probe = path.join(SRC, "features", "auth", "probe.ts");
    expect(filesNaming("ADMIN", { [probe]: 'if (role === "ADMIN") {}' })).toEqual([
      "features/auth/probe.ts",
    ]);
    expect(filesNaming("ADMIN", { [[...ALLOWED][0] ?? ""]: '"ADMIN"' })).toEqual([]);
  });

  it("appears in src/ only in roles.ts and the generated client", async () => {
    const files = await sourceFiles();
    expect(Object.keys(files)).toContain([...ALLOWED][0]);
    expect(Object.keys(files).length).toBeGreaterThan(10);
    expect(filesNaming("ADMIN", files)).toEqual([]);
  });
});
