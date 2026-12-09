// The console may grant a role fewer actions than the contract allows, never more: each action in
// roles.ts is checked against the `x-roles` of its endpoint in contracts/bank_agent.yaml, and
// against the role notes in that endpoint's description (SPEC_DECISIONS 76: SPEC 6.2 decides what
// the console shows, the contract is the upper limit, the bank enforces every role).
import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ROLE_ACTIONS, type Action, type Role } from "@/config/roles";

const YAML_TEXT = readFileSync(
  path.resolve(__dirname, "..", "..", "contracts", "bank_agent.yaml"),
  "utf8",
);

interface Operation {
  roles: string[];
  text: string;
}

/** Every operation of `paths:` by "METHOD /path", with its `x-roles` list and its raw text. */
function readOperations(yaml: string): Map<string, Operation> {
  const lines = yaml.split("\n");
  const start = lines.indexOf("paths:");
  const end = lines.findIndex((line, i) => i > start && /^\S/.test(line));
  const operations = new Map<string, Operation>();
  let route = "";
  let key = "";
  for (const line of lines.slice(start + 1, end < 0 ? undefined : end)) {
    const routeMatch = /^ {2}(\/\S*):$/.exec(line);
    const methodMatch = /^ {4}(get|post|put|patch|delete):$/.exec(line);
    if (routeMatch) {
      route = routeMatch[1]!;
      key = "";
    } else if (methodMatch) {
      key = `${methodMatch[1]!.toUpperCase()} ${route}`;
      operations.set(key, { roles: [], text: "" });
    } else if (key) {
      const operation = operations.get(key)!;
      operation.text += `${line}\n`;
      const rolesMatch = /^ {6}x-roles: \[(.*)\]$/.exec(line);
      if (rolesMatch) operation.roles = rolesMatch[1]!.split(",").map((role) => role.trim());
    }
  }
  return operations;
}

/** The endpoint that carries each action, and the contract's role note for it, if it has one. */
const ENDPOINT: Readonly<Record<Action, { operation: string; note?: RegExp; only?: Role }>> = {
  UPLOAD_BACK_BOOK: { operation: "POST /v1/tapes" },
  UPLOAD_PLEDGE: { operation: "POST /v1/tapes" },
  UPLOAD_RELEASE: {
    operation: "POST /v1/tapes",
    note: /A RELEASE upload requires CREDIT_OFFICER/,
    only: "CREDIT_OFFICER",
  },
  START_REVIEW: {
    operation: "POST /v1/alerts/{alert_id}/review",
    note: /START_REVIEW moves NEW to REVIEWING \(ANALYST or CREDIT_OFFICER\)/,
  },
  SUBMIT_POSITION: {
    operation: "POST /v1/alerts/{alert_id}/review",
    note: /SUBMIT_POSITION \(CREDIT_OFFICER only/,
    only: "CREDIT_OFFICER",
  },
  RELEASE_LOANS: { operation: "POST /v1/releases" },
  REGISTRY_SYNC: { operation: "POST /v1/registry/sync" },
  RETRY_TAPE: { operation: "POST /v1/tapes/{submission_id}/retry" },
  VERIFY_INTEGRITY: { operation: "POST /v1/integrity/verify" },
};

const OPERATIONS = readOperations(YAML_TEXT);

/** The roles of `grants` that the contract does not allow for `action`. */
function rolesBeyondContract(
  grants: Readonly<Record<Role, readonly Action[]>>,
  action: Action,
): Role[] {
  const { operation, only } = ENDPOINT[action];
  const allowed = only ? [only] : OPERATIONS.get(operation)!.roles;
  return (Object.keys(grants) as Role[]).filter(
    (role) => grants[role].includes(action) && !allowed.includes(role),
  );
}

const ACTIONS = Object.keys(ENDPOINT) as Action[];

describe("roles.ts against bank_agent.yaml", () => {
  it("reads an x-roles list for every operation", () => {
    expect(OPERATIONS.size).toBeGreaterThan(20);
    for (const [name, operation] of OPERATIONS) {
      expect(operation.roles.length, name).toBeGreaterThan(0);
    }
  });

  it("lists every action of roles.ts", () => {
    const granted = new Set(Object.values(ROLE_ACTIONS).flat());
    expect([...granted].sort()).toEqual([...ACTIONS].sort());
  });

  it.each(ACTIONS.map((action) => [action]))(
    "%s: its endpoint exists and its role note is in the contract",
    (action) => {
      const { operation, note } = ENDPOINT[action];
      const found = OPERATIONS.get(operation);
      expect(found, operation).toBeDefined();
      if (note) expect(found!.text).toMatch(note);
    },
  );

  it.each(ACTIONS.map((action) => [action]))(
    "%s: granted to no role the contract does not allow",
    (action) => {
      expect(rolesBeyondContract(ROLE_ACTIONS, action)).toEqual([]);
    },
  );

  it("reports an action given to a role the contract does not allow", () => {
    const widened = (role: Role, action: Action) => ({
      ...ROLE_ACTIONS,
      [role]: [...ROLE_ACTIONS[role], action],
    });
    // The endpoint's x-roles excludes the role.
    expect(rolesBeyondContract(widened("ANALYST", "RETRY_TAPE"), "RETRY_TAPE")).toEqual([
      "ANALYST",
    ]);
    expect(rolesBeyondContract(widened("ANALYST", "RELEASE_LOANS"), "RELEASE_LOANS")).toEqual([
      "ANALYST",
    ]);
    expect(rolesBeyondContract(widened("ADMIN", "UPLOAD_PLEDGE"), "UPLOAD_PLEDGE")).toEqual([
      "ADMIN",
    ]);
    // The endpoint allows the role, but its description limits the action to CREDIT_OFFICER.
    expect(rolesBeyondContract(widened("ANALYST", "UPLOAD_RELEASE"), "UPLOAD_RELEASE")).toEqual([
      "ANALYST",
    ]);
    expect(rolesBeyondContract(widened("ANALYST", "SUBMIT_POSITION"), "SUBMIT_POSITION")).toEqual([
      "ANALYST",
    ]);
  });

  it("allows fewer roles than the contract: ADMIN does not sync, CREDIT_OFFICER does not verify", () => {
    expect(OPERATIONS.get("POST /v1/registry/sync")!.roles).toContain("ADMIN");
    expect(OPERATIONS.get("POST /v1/integrity/verify")!.roles).toContain("CREDIT_OFFICER");
    expect(ROLE_ACTIONS.ADMIN).not.toContain("REGISTRY_SYNC");
    expect(ROLE_ACTIONS.CREDIT_OFFICER).not.toContain("VERIFY_INTEGRITY");
  });
});
