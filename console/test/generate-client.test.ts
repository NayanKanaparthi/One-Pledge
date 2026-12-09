// The drift check fails when a contract changes and src/generated was not regenerated
// (WP4a edge case; SPEC_DECISIONS 62). Each case edits a temporary copy, never contracts/.
import { execFile } from "node:child_process";
import { copyFile, cp, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { promisify } from "node:util";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

const run = promisify(execFile);
const CONSOLE_DIR = path.resolve(__dirname, "..");
const CONTRACTS_DIR = path.resolve(CONSOLE_DIR, "..", "contracts");
const SCRIPT = path.join(CONSOLE_DIR, "scripts", "generate-client.mjs");

interface CheckResult {
  code: number;
  stdout: string;
  stderr: string;
}

async function check(contractsDir: string): Promise<CheckResult> {
  try {
    const { stdout, stderr } = await run("node", [SCRIPT, "--check", "--contracts", contractsDir]);
    return { code: 0, stdout, stderr };
  } catch (error) {
    const failed = error as { code: number; stdout: string; stderr: string };
    return { code: failed.code, stdout: failed.stdout, stderr: failed.stderr };
  }
}

async function replaceOnce(file: string, before: string, after: string): Promise<void> {
  const text = await readFile(file, "utf8");
  expect(text.split(before)).toHaveLength(2);
  await writeFile(file, text.replace(before, after), "utf8");
}

describe("generate:check", () => {
  let copy: string;

  beforeEach(async () => {
    copy = await mkdtemp(path.join(tmpdir(), "onepledge-contracts-"));
    // The YAML files reference their examples by relative $ref, so the examples come along.
    for (const name of ["bank_agent.yaml", "registry.yaml"]) {
      await copyFile(path.join(CONTRACTS_DIR, name), path.join(copy, name));
    }
    await cp(path.join(CONTRACTS_DIR, "examples"), path.join(copy, "examples"), {
      recursive: true,
    });
  });

  afterEach(async () => {
    await rm(copy, { recursive: true, force: true });
  });

  it("passes when the committed files match the contracts", async () => {
    const result = await check(copy);
    expect(result.code).toBe(0);
    expect(result.stdout).toContain("matches");
  });

  it("fails naming bank_agent.ts when a field is added to Loan", async () => {
    // The new property goes first in Loan's properties map.
    await replaceOnce(
      path.join(copy, "bank_agent.yaml"),
      "      properties:\n        loan_id:\n          type: string\n          format: uuid\n        facility_id:\n          type: string\n          format: uuid\n        first_submission_id:\n",
      "      properties:\n        drift_probe:\n          type: string\n        loan_id:\n          type: string\n          format: uuid\n        facility_id:\n          type: string\n          format: uuid\n        first_submission_id:\n",
    );
    const result = await check(copy);
    expect(result.code).toBe(1);
    expect(result.stderr).toContain("out of date with the contracts: src/generated/bank_agent.ts");
    expect(result.stderr).not.toContain("src/generated/registry.ts");
  });

  it("fails naming registry.ts when an enum value is removed", async () => {
    await replaceOnce(
      path.join(copy, "registry.yaml"),
      "            enum: [headers, full]\n",
      "            enum: [headers]\n",
    );
    const result = await check(copy);
    expect(result.code).toBe(1);
    expect(result.stderr).toContain("out of date with the contracts: src/generated/registry.ts");
    expect(result.stderr).toContain("npm run generate");
  });
});
