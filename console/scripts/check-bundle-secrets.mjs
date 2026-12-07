// Fails if a console secret is in the browser bundle (SPEC 3; CLAUDE.md "Console rules";
// SPEC_DECISIONS 108). Run after `npm run build` with the same environment the build had:
//
//   node scripts/check-bundle-secrets.mjs              search .next/static
//   node scripts/check-bundle-secrets.mjs --dir DIR    search DIR instead
//
// It reads the auditor key, the operator password and its hash, and the session secret from the
// environment, searches every file under the directory for each value, and prints only names,
// never a value. Exit 0 when none is found; 1 when one is found, a value is unset or the directory
// is missing.
import { readdir, readFile, stat } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const CONSOLE_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const SECRET_NAMES = [
  "REGISTRY_AUDITOR_API_KEY",
  "OPERATOR_PASSWORD",
  "OPERATOR_PASSWORD_HASH",
  "CONSOLE_SESSION_SECRET",
];

async function filesUnder(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(
    entries.map((entry) => {
      const full = path.join(dir, entry.name);
      return entry.isDirectory() ? filesUnder(full) : [full];
    }),
  );
  return nested.flat();
}

function parseArguments(argv) {
  if (argv.length === 0) return path.join(CONSOLE_DIR, ".next", "static");
  if (argv.length === 2 && argv[0] === "--dir") return path.resolve(argv[1]);
  throw new Error("usage: check-bundle-secrets.mjs [--dir DIR]");
}

async function main() {
  const dir = parseArguments(process.argv.slice(2));
  const missing = SECRET_NAMES.filter((name) => !process.env[name]);
  if (missing.length > 0) {
    console.error(`check-bundle-secrets: unset, so nothing can be checked: ${missing.join(", ")}`);
    return 1;
  }
  const isDir = await stat(dir).then(
    (s) => s.isDirectory(),
    () => false,
  );
  if (!isDir) {
    console.error(`check-bundle-secrets: ${dir} is not a directory; run npm run build first`);
    return 1;
  }
  const files = await filesUnder(dir);
  const found = [];
  for (const file of files) {
    const text = await readFile(file, "latin1");
    for (const name of SECRET_NAMES) {
      if (text.includes(process.env[name])) found.push(`${name} in ${path.relative(dir, file)}`);
    }
  }
  if (found.length > 0) {
    console.error(
      `check-bundle-secrets: secret found in the browser bundle:\n  ${found.join("\n  ")}`,
    );
    return 1;
  }
  console.log(`check-bundle-secrets: ${files.length} files, none holds ${SECRET_NAMES.join(", ")}`);
  return 0;
}

process.exitCode = await main();
