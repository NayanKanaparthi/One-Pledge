// Brings the stack to the state a scene starts from (SPEC_DECISIONS 117). The existing state check
// (infra/scripts/stack_state.py through the stack-check tools service) runs first; only when the
// stack is not in the expected state does it run infra/scripts/reset.sh and then
// infra/scripts/replay-to.sh. These scripts print no secret value (SPEC_DECISIONS 58 to 60); their
// output is shown only when one of them fails.
import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";

import { REPO } from "./env";

export type Expected = "start" | `S${number}${number}`;

function dockerEnv(): NodeJS.ProcessEnv {
  return {
    ...process.env,
    PATH: `${path.join(os.homedir(), ".docker", "bin")}:${process.env.PATH ?? ""}`,
  };
}

function run(command: string, args: string[]): { ok: boolean; output: string } {
  const result = spawnSync(command, args, {
    cwd: REPO,
    encoding: "utf-8",
    env: {
      ...process.env,
      PATH: `${path.join(os.homedir(), ".docker", "bin")}:${process.env.PATH ?? ""}`,
    },
    maxBuffer: 64 * 1024 * 1024,
  });
  return { ok: result.status === 0, output: `${result.stdout ?? ""}${result.stderr ?? ""}` };
}

function must(command: string, args: string[]): void {
  const result = run(command, args);
  if (!result.ok)
    throw new Error(`${path.basename(command)} ${args.join(" ")} failed:\n${result.output}`);
}

/** True when the stack is at the start of scene 1 ("start") or at the end of the given step. */
export function isAt(expected: Expected): boolean {
  return run("docker", [
    "compose",
    "-f",
    "infra/compose.yaml",
    "run",
    "--rm",
    "--no-deps",
    "stack-check",
    "--expect",
    expected,
  ]).ok;
}

/** Leaves the stack at `expected`: as it is when the check passes, else reset and replayed. */
export function ensureAt(expected: Expected): "kept" | "rebuilt" {
  if (isAt(expected)) return "kept";
  must("infra/scripts/reset.sh", []);
  if (expected !== "start") must("infra/scripts/replay-to.sh", [expected]);
  return "rebuilt";
}

/** Runs an infra script from the repository root; its exit code and output (no secret, D110, D111). */
export function runScript(script: string, args: string[] = []): { code: number; output: string } {
  const result = spawnSync(path.join("infra", "scripts", script), args, {
    cwd: REPO,
    encoding: "utf-8",
    env: dockerEnv(),
    maxBuffer: 16 * 1024 * 1024,
  });
  return { code: result.status ?? -1, output: `${result.stdout ?? ""}${result.stderr ?? ""}` };
}
