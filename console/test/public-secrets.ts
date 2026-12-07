// The words that mark a NEXT_PUBLIC_ name as holding a key (SPEC_DECISIONS 63). eslint.config.mjs
// uses the same words in its no-restricted-syntax rule.
export const PUBLIC_KEY_NAME = /NEXT_PUBLIC_\w*(KEY|SECRET|TOKEN|PASSWORD|HASH|CREDENTIAL)/gi;

/** Every NEXT_PUBLIC_ name in `text` that says it holds a key. */
export function publicKeyNames(text: string): string[] {
  return [...text.matchAll(PUBLIC_KEY_NAME)].map((match) => match[0]);
}
