// Fails on a component file over 150 lines (FULL "Rules for all code": a component stays under
// about 150 lines; SPEC 3; SPEC_DECISIONS 136). Part of `npm run lint`.
//
//   node scripts/check-component-size.mjs              check src/
//   node scripts/check-component-size.mjs --dir DIR    check DIR instead
//
// Counts the lines of every .tsx file under the directory, except src/generated/. Exit 0 when none
// is over the limit; 1 naming each file that is, or when the directory is missing.
import { readdir, readFile, stat } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const LIMIT = 150;
const CONSOLE_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

async function tsxUnder(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(
    entries.map((entry) => {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) return entry.name === "generated" ? [] : tsxUnder(full);
      return entry.name.endsWith(".tsx") ? [full] : [];
    }),
  );
  return nested.flat();
}

function lineCount(text) {
  const lines = text.split("\n");
  return lines.at(-1) === "" ? lines.length - 1 : lines.length;
}

async function main() {
  const flag = process.argv.indexOf("--dir");
  const dir = flag === -1 ? path.join(CONSOLE_DIR, "src") : path.resolve(process.argv[flag + 1]);
  if (!(await stat(dir).catch(() => null))?.isDirectory()) {
    console.error(`check-component-size: ${dir} is not a directory`);
    process.exit(1);
  }
  const files = await tsxUnder(dir);
  const over = [];
  for (const file of files) {
    const lines = lineCount(await readFile(file, "utf8"));
    if (lines > LIMIT) over.push(`${path.relative(dir, file)}: ${lines} lines`);
  }
  if (over.length > 0) {
    console.error(`check-component-size: over ${LIMIT} lines:\n  ${over.join("\n  ")}`);
    process.exit(1);
  }
  console.log(`check-component-size: ${files.length} files, none over ${LIMIT} lines`);
}

await main();
