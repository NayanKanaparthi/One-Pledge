// The words that mark a NEXT_PUBLIC_ name as holding a key (SPEC_DECISIONS 63). eslint.config.mjs
// uses the same words in its no-restricted-syntax rule.
export const PUBLIC_KEY_NAME = /NEXT_PUBLIC_\w*(KEY|SECRET|TOKEN|PASSWORD|HASH|CREDENTIAL)/gi;

/** Every NEXT_PUBLIC_ name in `text` that says it holds a key. */
export function publicKeyNames(text: string): string[] {
  return [...text.matchAll(PUBLIC_KEY_NAME)].map((match) => match[0]);
}

// Files under console/ that the scan reads, by name: source, config, docs, styles, env files, the
// Dockerfile, YAML, shell scripts and .npmrc (SPEC_DECISIONS 63).
const CONSOLE_SCANNED =
  /\.(ts|tsx|mts|cts|js|jsx|mjs|cjs|json|css|md|yaml|yml|sh)$|^\.env|^\.npmrc$|^Dockerfile/;

/** True when the scan reads a console file of this name. */
export function isScannedConsoleFile(name: string): boolean {
  return CONSOLE_SCANNED.test(name) && name !== "package-lock.json";
}

/** True when the scan reads an infra/ file of this name: the stack's Compose files. */
export function isScannedInfraFile(name: string): boolean {
  return /^compose.*\.yaml$/.test(name);
}
