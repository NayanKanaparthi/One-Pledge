// Generates the console's API types from the contracts and checks them for drift (SPEC 6.1;
// SPEC_DECISIONS 14, 62). The output is never edited by hand.
//
//   node scripts/generate-client.mjs                    write src/generated/<name>.ts
//   node scripts/generate-client.mjs --check            exit 1 if a committed file differs
//   node scripts/generate-client.mjs --contracts DIR    read the YAML files from DIR
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import openapiTS, { astToString } from "openapi-typescript";

const CONSOLE_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const OUTPUT_DIR = path.join(CONSOLE_DIR, "src", "generated");
const CONTRACTS = ["bank_agent", "registry"];

function parseArguments(argv) {
  const options = { check: false, contracts: path.resolve(CONSOLE_DIR, "..", "contracts") };
  for (let index = 0; index < argv.length; index += 1) {
    const argument = argv[index];
    if (argument === "--check") {
      options.check = true;
    } else if (argument === "--contracts" && argv[index + 1]) {
      options.contracts = path.resolve(argv[index + 1]);
      index += 1;
    } else {
      throw new Error(
        `usage: generate-client.mjs [--check] [--contracts DIR] (unknown: ${argument})`,
      );
    }
  }
  return options;
}

async function render(contractsDir, name) {
  const source = pathToFileURL(path.join(contractsDir, `${name}.yaml`));
  const ast = await openapiTS(source);
  const header = [
    `// Generated from contracts/${name}.yaml by console/scripts/generate-client.mjs.`,
    "// Do not edit by hand: change the contract, then run npm run generate.",
    "",
  ].join("\n");
  return `${header}\n${astToString(ast)}`;
}

async function readOrNull(file) {
  try {
    return await readFile(file, "utf8");
  } catch (error) {
    if (error.code === "ENOENT") return null;
    throw error;
  }
}

async function main() {
  const options = parseArguments(process.argv.slice(2));
  const stale = [];
  for (const name of CONTRACTS) {
    const target = path.join(OUTPUT_DIR, `${name}.ts`);
    const expected = await render(options.contracts, name);
    if (!options.check) {
      await writeFile(target, expected, "utf8");
      process.stdout.write(`generate: wrote src/generated/${name}.ts\n`);
    } else if ((await readOrNull(target)) !== expected) {
      stale.push(`src/generated/${name}.ts`);
    }
  }
  if (stale.length > 0) {
    process.stderr.write(
      `generate:check: out of date with the contracts: ${stale.join(", ")}. Run npm run generate.\n`,
    );
    process.exitCode = 1;
  } else if (options.check) {
    process.stdout.write(
      "generate:check: src/generated matches contracts/bank_agent.yaml and registry.yaml\n",
    );
  }
}

await main();
