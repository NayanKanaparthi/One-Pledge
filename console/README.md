# OnePledge console (layer 3)

The web console for every role: bank analyst and credit officer screens, the operator view and the auditor view (`docs/layer3/SPEC.md`). Next.js, TypeScript strict, Tailwind and shadcn/ui (`docs/layer3/SPEC_DECISIONS.md` decision 61).

The console shows what the bank agents and the registry return. It holds no business rule.

## Commands

Run from `console/`, with Node 22.12 or later.

| Command                      | What it does                                                                                 |
| ---------------------------- | -------------------------------------------------------------------------------------------- |
| `npm ci`                     | Installs the exact versions of `package-lock.json`                                           |
| `npm run dev`                | Starts the console at `http://localhost:3000`, the origin the banks allow (decisions 19, 64) |
| `npm run build`, `npm start` | Production build, then serve it at `http://localhost:3000`                                   |
| `npm run generate`           | Regenerates `src/generated/` from `contracts/bank_agent.yaml` and `contracts/registry.yaml`  |
| `npm run generate:check`     | Exits 1 if `src/generated/` differs from what the contracts give (decision 62)               |
| `npm run lint`               | ESLint, then Prettier check                                                                  |
| `npm run format`             | Prettier write, then ESLint fix                                                              |
| `npm run typecheck`          | `tsc --noEmit`                                                                               |
| `npm test`                   | Vitest unit and component tests                                                              |

Work package done-check: `npm ci && npm run generate:check && npm run lint && npm run typecheck && npm test`.

Next telemetry is off in every script.

## Folders

| Folder                        | Contents                                                                                                 |
| ----------------------------- | -------------------------------------------------------------------------------------------------------- |
| `src/generated/`              | Types generated from the contracts. Never edited by hand; change the contract and run `npm run generate` |
| `src/lib/api/`                | `createBankClient`, the openapi-fetch client typed by the generated `paths`                              |
| `src/components/layout/`      | `AppShell`, the frame of every page (decision 65)                                                        |
| `src/components/table/`       | `ListView`, `DataTable`, `Pager` and the `ListState` type (decision 66)                                  |
| `src/components/state/`       | The loading, empty and error views (decision 66)                                                         |
| `src/app/healthz/`            | The health page, `GET /healthz`, open without a login (decision 67)                                      |
| `src/app/`                    | Pages and, from WP12, server routes                                                                      |
| `scripts/generate-client.mjs` | The generator and drift check                                                                            |
| `test/`                       | Unit and component tests. `test/contract-types.typecheck.ts` is checked by `tsc`, not run                |

Feature folders (`src/features/`) and the role map (`src/config/roles.ts`) come with the packages that use them.

## The contract is the type

Every call goes through a client typed by `src/generated/`. A path, method, parameter, enum value or field that is not in the YAML fails `npm run typecheck`. `test/contract-types.typecheck.ts` holds examples marked `@ts-expect-error`. If the contract gained one of them, the directive would become unused and the type check would fail. If the contract changes and nobody runs `npm run generate`, `npm run generate:check` fails.

## Keys stay on the server

Next copies every `NEXT_PUBLIC_` variable into the browser bundle. A `NEXT_PUBLIC_` name that contains `KEY`, `SECRET`, `TOKEN`, `PASSWORD`, `HASH` or `CREDENTIAL` fails `npm run lint` (when read through `process.env`) and `npm test` (anywhere in `console/`, env files included) (decision 63; `CLAUDE.md` "Console rules").

## Lists and their states

A feature's data hook turns a contract list response into a `ListState` and hands it to `ListView`, which only displays it (decision 66):

| State                         | What the screen shows                                                                                              |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `loading`                     | "Loading ..." in a `role="status"` line, no table                                                                  |
| `error` with a contract error | The error's `code`, `message` and `request_id` in a `role="alert"` box, as the service sent them; no request value |
| `error` with no body          | "The service did not answer." in the same box                                                                      |
| `ready`, no rows              | The feature's empty sentence; the pager stays only when `total` says rows exist on an earlier page                 |
| `ready`, rows                 | The table, one row per item as returned, and "Rows 1 to 50 of 57" with Previous and Next                           |

Previous and Next report the new `offset`; the hook fetches that page.

## Calls go through the typed client

In `src/`, outside `src/lib/api/`, ESLint reports `fetch`, `window.fetch`, `globalThis.fetch`, `XMLHttpRequest`, `EventSource`, `WebSocket`, `navigator.sendBeacon` and imports of `openapi-fetch` or another HTTP library (decision 69). Components and hooks call the banks and the registry through the clients in `src/lib/api/`, typed by `src/generated/`. `test/network-rule.test.ts` shows each form is reported.

## In the stack

`infra/scripts/up.sh` builds `console/Dockerfile` as `onepledge-stack/console:local` and runs it at `http://localhost:3000` (decision 68). The image build sets `CONSOLE_STANDALONE=1`, so `next build` writes the self-contained server the image runs; a plain `npm run build` does not, so `npm start` still works locally. Stop the stack's console before you run `npm run dev`, because both use port 3000.

CI job `console` runs `npm ci`, `generate:check`, `lint`, `typecheck`, `test` and the standalone build (decision 70).
