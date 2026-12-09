// @vitest-environment node
// The bundle secret check (WP12 done-check; SPEC_DECISIONS 108) finds a secret planted in a bundle,
// passes a clean one, and refuses to pass when a value is unset or the directory is missing. Each
// case uses a temporary directory, never .next/.
import { execFile } from "node:child_process";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { promisify } from "node:util";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

const run = promisify(execFile);
const SCRIPT = path.resolve(__dirname, "..", "scripts", "check-bundle-secrets.mjs");
const VALUES = {
  REGISTRY_AUDITOR_API_KEY: "opa_planted-key-0123456789abcdefghij",
  OPERATOR_PASSWORD: "planted-password-0123456789",
  OPERATOR_PASSWORD_HASH: "scrypt:N=131072,r=8,p=1:c2FsdA:a2V5a2V5",
  CONSOLE_SESSION_SECRET: "planted-session-secret-0123456789",
};

async function check(dir: string, env: Record<string, string> = VALUES) {
  try {
    const { stdout, stderr } = await run("node", [SCRIPT, "--dir", dir], {
      env: { ...env, PATH: process.env.PATH ?? "", NODE_ENV: "test" },
    });
    return { code: 0, out: stdout + stderr };
  } catch (error) {
    const failed = error as { code: number; stdout: string; stderr: string };
    return { code: failed.code, out: failed.stdout + failed.stderr };
  }
}

describe("check-bundle-secrets", () => {
  let dir: string;
  beforeEach(async () => {
    dir = await mkdtemp(path.join(tmpdir(), "bundle-"));
    await mkdir(path.join(dir, "chunks"));
    await writeFile(path.join(dir, "chunks", "app.js"), "console.log('clean');");
  });
  afterEach(() => rm(dir, { recursive: true, force: true }));

  it("passes a bundle that holds none of the values", async () => {
    const { code, out } = await check(dir);
    expect(code).toBe(0);
    expect(out).toContain("1 files");
  });

  it.each(Object.keys(VALUES))(
    "fails when %s is planted, naming it but not printing it",
    async (name) => {
      const value = VALUES[name as keyof typeof VALUES];
      await writeFile(path.join(dir, "chunks", "page.js"), `const x = ${JSON.stringify(value)};`);
      const { code, out } = await check(dir);
      expect(code).toBe(1);
      expect(out).toContain(`${name} in chunks/page.js`);
      expect(out).not.toContain(value);
    },
  );

  it("fails when a value is unset, so a run without the build's environment cannot pass", async () => {
    const rest = Object.fromEntries(
      Object.entries(VALUES).filter(([name]) => name !== "CONSOLE_SESSION_SECRET"),
    );
    const { code, out } = await check(dir, rest);
    expect(code).toBe(1);
    expect(out).toContain("CONSOLE_SESSION_SECRET");
  });

  it("fails when the directory does not exist", async () => {
    const { code } = await check(path.join(dir, "missing"));
    expect(code).toBe(1);
  });
});
