// @vitest-environment node
// The two WP16 code-rule checks (SPEC_DECISIONS 136, 137): a component over 150 lines, and a value
// that is not an id in a URL the console builds. Each case plants files in a temporary directory.
import { execFile } from "node:child_process";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { promisify } from "node:util";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

const run = promisify(execFile);
const SCRIPTS = path.resolve(__dirname, "..", "scripts");

async function check(script: string, dir: string) {
  try {
    const { stdout, stderr } = await run("node", [path.join(SCRIPTS, script), "--dir", dir]);
    return { code: 0, out: stdout + stderr };
  } catch (error) {
    const failed = error as { code: number; stdout: string; stderr: string };
    return { code: failed.code, out: failed.stdout + failed.stderr };
  }
}

const lines = (n: number) =>
  Array.from({ length: n }, (_, i) => `// line ${i + 1}`).join("\n") + "\n";

describe("check-component-size", () => {
  let dir: string;
  beforeEach(async () => {
    dir = await mkdtemp(path.join(tmpdir(), "size-"));
    await mkdir(path.join(dir, "features"));
  });
  afterEach(() => rm(dir, { recursive: true, force: true }));

  it("passes a component of exactly 150 lines", async () => {
    await writeFile(path.join(dir, "features", "ok.tsx"), lines(150));
    const { code, out } = await check("check-component-size.mjs", dir);
    expect(code).toBe(0);
    expect(out).toContain("1 files, none over 150 lines");
  });

  it("fails on a component of 151 lines and names it", async () => {
    await writeFile(path.join(dir, "features", "big.tsx"), lines(151));
    const { code, out } = await check("check-component-size.mjs", dir);
    expect(code).toBe(1);
    expect(out).toContain(`${path.join("features", "big.tsx")}: 151 lines`);
  });

  it("skips generated files and .ts files", async () => {
    await mkdir(path.join(dir, "generated"));
    await writeFile(path.join(dir, "generated", "types.tsx"), lines(400));
    await writeFile(path.join(dir, "features", "hook.ts"), lines(400));
    expect((await check("check-component-size.mjs", dir)).code).toBe(0);
  });

  it("fails when the directory is missing", async () => {
    expect((await check("check-component-size.mjs", path.join(dir, "absent"))).code).toBe(1);
  });
});

describe("check-raw-routes", () => {
  let dir: string;
  beforeEach(async () => {
    dir = await mkdtemp(path.join(tmpdir(), "routes-"));
    await mkdir(path.join(dir, "features"));
  });
  afterEach(() => rm(dir, { recursive: true, force: true }));

  const plant = (name: string, body: string) => writeFile(path.join(dir, "features", name), body);

  it("passes ids, paging, state and a value the file checks with isUuid", async () => {
    await plant(
      "ok.tsx",
      [
        "<Link href={`/loans/${loan.loan_id}`} />",
        "<Link href={`/loans?submission=${submissionId}&state=${state}`} />",
        "router.push(`/tapes/${id}`);",
        "{isUuid(earlier) ? <Link href={`/tapes/${earlier}`} /> : null}",
      ].join("\n"),
    );
    const { code, out } = await check("check-raw-routes.mjs", dir);
    expect(code).toBe(0);
    expect(out).toContain("4 URL templates");
  });

  it.each([
    ["an href with a VIN", "<Link href={`/loans/${loan.vin}`} />", "${loan.vin}"],
    ["a push with an amount", "router.push(`/loans?amount=${amount}`);", "${amount}"],
    [
      "a conditional replace with a loan number",
      "router.replace(q ? `/loans?n=${loan_number}` : pathname);",
      "${loan_number}",
    ],
    ["a fetch with a borrower", "fetch(`/api/x/${borrower_ref}`);", "${borrower_ref}"],
  ])("fails on %s and names it", async (_case, line, value) => {
    await plant("bad.tsx", `${line}\n`);
    const { code, out } = await check("check-raw-routes.mjs", dir);
    expect(code).toBe(1);
    expect(out).toContain(`${path.join("features", "bad.tsx")}:1: ${value}`);
  });

  it("fails on a query name that is not allowed in a URLSearchParams", async () => {
    await plant("query.ts", 'const q = new URLSearchParams();\nq.set("vin", vin);\n');
    const { code, out } = await check("check-raw-routes.mjs", dir);
    expect(code).toBe(1);
    expect(out).toContain('query name "vin"');
  });

  it("allows `text` only in the loans screen", async () => {
    await plant("other.tsx", "router.replace(text ? `${pathname}?${text}` : pathname);\n");
    expect((await check("check-raw-routes.mjs", dir)).code).toBe(1);
    await rm(path.join(dir, "features", "other.tsx"));
    await mkdir(path.join(dir, "features", "loans"));
    await writeFile(
      path.join(dir, "features", "loans", "loans-screen.tsx"),
      "router.replace(text ? `${pathname}?${text}` : pathname);\n",
    );
    expect((await check("check-raw-routes.mjs", dir)).code).toBe(0);
  });
});
