// Fails when the console could put a raw loan value in a URL (SPEC 3: "No raw loan value in a URL
// path or query string"; bank_agent.yaml "Conventions"; SPEC_DECISIONS 137). Part of `npm run lint`.
//
//   node scripts/check-raw-routes.mjs              check src/
//   node scripts/check-raw-routes.mjs --dir DIR    check DIR instead
//
// In every .ts and .tsx file under the directory, except src/generated/:
//
// 1. Each template literal used as `href={...}`, in `.push(...)`, `.replace(...)` or `fetch(...)`,
//    also after a condition on the same line (`cond ? `/a/${x}` : b`), may interpolate only an id (a name that is `id` or ends in `Id` or `_id`), a name the same
//    file passes through `isUuid(...)`, `pathname`, a paging value (`offset`, `limit`, `seq`), a
//    loan `state` enum value, or a name listed for that one file in ALLOWED_IN_FILE.
// 2. In a file that builds a URLSearchParams, each `.set("name", ...)` or `.append("name", ...)`
//    must use a query name from QUERY_NAMES.
//
// Exit 0 when nothing is found; 1 naming each file, line and value, or when the directory is missing.
import { readdir, readFile, stat } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const CONSOLE_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ROUTE_TEMPLATE = /(?:href=\{|\.push\(|\.replace\(|fetch\()[^`;\n]*?`([^`]*)`/g;
const INTERPOLATION = /\$\{([^}]*)\}/g;
const ID_NAME = /^(id|[A-Za-z0-9_$]*Id|[A-Za-z0-9_$]*_id)$/;
const ALWAYS = new Set(["pathname", "offset", "limit", "seq", "state"]);
export const QUERY_NAMES = new Set(["state", "facility", "submission", "offset", "limit", "seq"]);
/** Names allowed in one file only, each with its reason. */
const ALLOWED_IN_FILE = {
  // `text` is the URLSearchParams string built three lines above from state, facility id and
  // submission id, which rule 2 checks.
  "features/loans/loans-screen.tsx": ["text"],
};

async function sourcesUnder(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(
    entries.map((entry) => {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) return entry.name === "generated" ? [] : sourcesUnder(full);
      return /\.tsx?$/.test(entry.name) ? [full] : [];
    }),
  );
  return nested.flat();
}

/** The last name of an expression such as `step.certificate.certificate_id` or `x ?? ""`. */
function lastName(expression) {
  const head = expression.split(/\?\?|\|\||\?|:/)[0].trim();
  return /([A-Za-z_$][\w$]*)\s*$/.exec(head)?.[1] ?? head;
}

function lineOf(text, index) {
  return text.slice(0, index).split("\n").length;
}

export function findRaw(relative, text) {
  const found = [];
  let routes = 0;
  const checked = new Set(
    [...text.matchAll(/isUuid\(\s*([A-Za-z_$][\w$.]*)\s*\)/g)].map((m) => lastName(m[1])),
  );
  const local = new Set(ALLOWED_IN_FILE[relative.split(path.sep).join("/")] ?? []);
  for (const route of text.matchAll(ROUTE_TEMPLATE)) {
    routes += 1;
    for (const part of route[1].matchAll(INTERPOLATION)) {
      const name = lastName(part[1]);
      if (ID_NAME.test(name) || ALWAYS.has(name) || checked.has(name) || local.has(name)) continue;
      found.push(`${relative}:${lineOf(text, route.index)}: \${${part[1].trim()}} in a URL`);
    }
  }
  if (text.includes("URLSearchParams")) {
    for (const set of text.matchAll(/\.(?:set|append)\(\s*["'`]([^"'`]+)["'`]/g)) {
      if (!QUERY_NAMES.has(set[1])) {
        found.push(`${relative}:${lineOf(text, set.index)}: query name "${set[1]}"`);
      }
    }
  }
  return { found, routes };
}

async function main() {
  const flag = process.argv.indexOf("--dir");
  const dir = flag === -1 ? path.join(CONSOLE_DIR, "src") : path.resolve(process.argv[flag + 1]);
  if (!(await stat(dir).catch(() => null))?.isDirectory()) {
    console.error(`check-raw-routes: ${dir} is not a directory`);
    process.exit(1);
  }
  const files = await sourcesUnder(dir);
  const found = [];
  let routes = 0;
  for (const file of files) {
    const result = findRaw(path.relative(dir, file), await readFile(file, "utf8"));
    found.push(...result.found);
    routes += result.routes;
  }
  if (found.length > 0) {
    console.error(`check-raw-routes: a value that is not an id in a URL:\n  ${found.join("\n  ")}`);
    process.exit(1);
  }
  console.log(
    `check-raw-routes: ${files.length} files, ${routes} URL templates, every value an id or an allowed name`,
  );
}

await main();
