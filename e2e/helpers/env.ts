// Reads named values from the repository's .env and infra/.env.stack (SPEC_DECISIONS 120). Only the
// asked-for key is returned; no value is ever printed, and an error names the key, never a value.
import { readFileSync } from "node:fs";
import path from "node:path";

export const REPO = path.resolve(import.meta.dirname, "..", "..");

function parse(file: string): Map<string, string> {
  const values = new Map<string, string>();
  for (const line of readFileSync(path.join(REPO, file), "utf-8").split(/\r?\n/)) {
    const match = /^\s*([A-Z0-9_]+)\s*=\s*(.*)$/.exec(line);
    if (!match) continue;
    let value = match[2]!.trim();
    if (value.length >= 2 && (value[0] === '"' || value[0] === "'") && value.endsWith(value[0]!)) {
      value = value.slice(1, -1);
    }
    values.set(match[1]!, value);
  }
  return values;
}

function read(file: string, key: string): string {
  const value = parse(file).get(key);
  if (!value) throw new Error(`${key} is not set in ${file}; run infra/scripts/up.sh first.`);
  return value;
}

/** A value of the root .env (layer 1: demo password, member ids). */
export function rootEnv(key: string): string {
  return read(".env", key);
}

/** A value of infra/.env.stack (layer 3 stack secrets). */
export function stackEnv(key: string): string {
  return read("infra/.env.stack", key);
}
