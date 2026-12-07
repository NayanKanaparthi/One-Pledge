import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";
import prettier from "eslint-config-prettier/flat";
import { defineConfig, globalIgnores } from "eslint/config";

// A NEXT_PUBLIC_ variable is inlined into the browser bundle, so its name must not say it holds a
// key (CLAUDE.md "Console rules"; SPEC_DECISIONS 63). test/no-public-secrets.test.ts uses the same words.
const KEY_NAME = "/^NEXT_PUBLIC_\\w*(KEY|SECRET|TOKEN|PASSWORD|HASH|CREDENTIAL)/i";
const KEY_MESSAGE =
  "No key in a NEXT_PUBLIC_ variable: it is sent to the browser. Keep keys on the console server (CLAUDE.md, Console rules).";

const NETWORK_MESSAGE =
  "Call the bank or registry through the typed client in src/lib/api/ (generated from contracts/), never directly (SPEC_DECISIONS 14, 69).";

export default defineConfig([
  ...nextVitals,
  ...nextTypescript,
  prettier,
  {
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: `MemberExpression[object.object.name='process'][object.property.name='env'][property.name=${KEY_NAME}]`,
          message: KEY_MESSAGE,
        },
        {
          selector: `MemberExpression[object.object.name='process'][object.property.name='env'][property.value=${KEY_NAME}]`,
          message: KEY_MESSAGE,
        },
      ],
    },
  },
  // Components and pages reach the banks and the registry only through the clients of src/lib/api/,
  // typed by src/generated/ (SPEC_DECISIONS 14, 69). Everywhere else in src/ a direct network call
  // or another HTTP library is an error. test/network-rule.test.ts shows each form fires.
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/lib/api/**"],
    rules: {
      "no-restricted-globals": [
        "error",
        ...["fetch", "XMLHttpRequest", "EventSource", "WebSocket"].map((name) => ({
          name,
          message: NETWORK_MESSAGE,
        })),
      ],
      "no-restricted-properties": [
        "error",
        ...["window", "globalThis", "self"].map((object) => ({
          object,
          property: "fetch",
          message: NETWORK_MESSAGE,
        })),
        { object: "navigator", property: "sendBeacon", message: NETWORK_MESSAGE },
      ],
      "no-restricted-imports": [
        "error",
        {
          paths: [
            "openapi-fetch",
            "axios",
            "ky",
            "got",
            "node-fetch",
            "undici",
            "http",
            "https",
            "node:http",
            "node:https",
          ].map((name) => ({ name, message: NETWORK_MESSAGE })),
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
