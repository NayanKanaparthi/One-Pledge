import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";
import prettier from "eslint-config-prettier/flat";
import { defineConfig, globalIgnores } from "eslint/config";

// A NEXT_PUBLIC_ variable is inlined into the browser bundle, so its name must not say it holds a
// key (CLAUDE.md "Console rules"; SPEC_DECISIONS 63). test/no-public-secrets.test.ts uses the same words.
const KEY_NAME = "/^NEXT_PUBLIC_\\w*(KEY|SECRET|TOKEN|PASSWORD|HASH|CREDENTIAL)/i";
const KEY_MESSAGE =
  "No key in a NEXT_PUBLIC_ variable: it is sent to the browser. Keep keys on the console server (CLAUDE.md, Console rules).";
const KEY_SYNTAX = [
  {
    selector: `MemberExpression[object.object.name='process'][object.property.name='env'][property.name=${KEY_NAME}]`,
    message: KEY_MESSAGE,
  },
  {
    selector: `MemberExpression[object.object.name='process'][object.property.name='env'][property.value=${KEY_NAME}]`,
    message: KEY_MESSAGE,
  },
];

const NETWORK_MESSAGE =
  "Call the bank or registry through the typed client in src/lib/api/ (generated from contracts/), never directly (SPEC_DECISIONS 14, 69).";
const COMPUTED_MESSAGE =
  "Name the module as a plain string, so the network rule can check it (SPEC_DECISIONS 69).";

// Modules that make network calls, with any subpath (openapi-fetch/dist/index.js too).
const NETWORK_MODULES = [
  "openapi-fetch",
  "axios",
  "ky",
  "got",
  "node-fetch",
  "undici",
  "(node:)?(http|https|http2|net|tls|dgram)",
];
const NETWORK_MODULE_SOURCE = `^(${NETWORK_MODULES.join("|")})(/.*)?$`;
// The same pattern for an esquery selector, which ends a regex at the first "/".
const NETWORK_MODULE_SELECTOR = `/${NETWORK_MODULE_SOURCE.replaceAll("/", "\\x2F")}/`;
const NETWORK_GLOBALS = ["fetch", "XMLHttpRequest", "EventSource", "WebSocket"];

export default defineConfig([
  ...nextVitals,
  ...nextTypescript,
  prettier,
  {
    rules: {
      "no-restricted-syntax": ["error", ...KEY_SYNTAX],
    },
  },
  // Components and pages reach the banks and the registry only through the clients of src/lib/api/,
  // typed by src/generated/ (SPEC_DECISIONS 14, 69). Everywhere else in src/ a direct network call
  // or another HTTP library is an error, in every script file type. test/network-rule.test.ts shows
  // each form fires. Lint cannot follow an alias such as `const g = globalThis; g.fetch()`
  // (SPEC_DECISIONS 69, known limit); review checks for it.
  {
    files: ["src/**/*.{ts,tsx,mts,cts,js,jsx,mjs,cjs}"],
    ignores: ["src/lib/api/**"],
    rules: {
      "no-restricted-globals": [
        "error",
        ...NETWORK_GLOBALS.map((name) => ({ name, message: NETWORK_MESSAGE })),
      ],
      "no-restricted-properties": [
        "error",
        ...["window", "globalThis", "self"].flatMap((object) =>
          NETWORK_GLOBALS.map((property) => ({ object, property, message: NETWORK_MESSAGE })),
        ),
        { object: "navigator", property: "sendBeacon", message: NETWORK_MESSAGE },
      ],
      "no-restricted-imports": [
        "error",
        { patterns: [{ regex: NETWORK_MODULE_SOURCE, message: NETWORK_MESSAGE }] },
      ],
      // This block's no-restricted-syntax replaces the one above for these files, so it repeats
      // the NEXT_PUBLIC_ key selectors.
      "no-restricted-syntax": [
        "error",
        ...KEY_SYNTAX,
        {
          selector: `ImportExpression[source.value=${NETWORK_MODULE_SELECTOR}]`,
          message: NETWORK_MESSAGE,
        },
        { selector: "ImportExpression[source.type!='Literal']", message: COMPUTED_MESSAGE },
        {
          selector: `CallExpression[callee.name='require'][arguments.0.value=${NETWORK_MODULE_SELECTOR}]`,
          message: NETWORK_MESSAGE,
        },
        {
          selector: "CallExpression[callee.name='require'][arguments.0.type!='Literal']",
          message: COMPUTED_MESSAGE,
        },
      ],
    },
  },
  // The generator owns src/generated/ (SPEC_DECISIONS 62); tsc still checks it.
  globalIgnores([
    ".next/**",
    "node_modules/**",
    "coverage/**",
    "next-env.d.ts",
    "src/generated/**",
  ]),
]);
