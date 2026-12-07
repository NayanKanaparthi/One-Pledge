// @vitest-environment node
// The scene 9 tamper scripts (SPEC_DECISIONS 6, 7, 110, 111, 114), run for real against a fake
// `docker` first on PATH. The fake logs every call and its stdin and answers like PostgreSQL would,
// so the tests prove what the scripts send and when they refuse, without a database.
import { spawnSync } from "node:child_process";
import {
  chmodSync,
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { describe, expect, it } from "vitest";

const SCRIPTS = path.resolve(__dirname, "..", "..", "infra", "scripts");
const APP_PASSWORD = "app-pw-4b1d9c0e7f";
const OWNER_PASSWORD = "owner-pw-93e2aa51c8";
const HASH = "ab".repeat(32);

// The fake docker. FAKE_* variables choose its answers; every call is appended to $FAKE_LOG.
const FAKE_DOCKER = `#!/usr/bin/env bash
set -u
input=""
if [ "\${1:-}" = "compose" ] && printf '%s ' "$@" | grep -q ' exec '; then input=$(cat); fi
{ printf 'ARGS %s\\n' "$*"; printf 'PGPASSWORD_SET %s\\n' "\${PGPASSWORD:+yes}"; printf 'STDIN %s\\n' "$input"; } >> "$FAKE_LOG"
case "$*" in
  *" ps -q postgres"*) [ -n "\${FAKE_PS:-}" ] && echo "$FAKE_PS"; exit 0 ;;
  "inspect "*) echo "\${FAKE_LABEL:-onepledge-stack}"; exit 0 ;;
esac
case "$input" in
  *pg_database*) echo "\${FAKE_DB_EXISTS:-1}" ;;
  *pg_tables*) echo 1 ;;
  *"min(seq)"*) echo "\${FAKE_MINSEQ:-7}" ;;
  *"count(*) FROM ledger_events WHERE seq"*) echo "\${FAKE_FOUND:-1}" ;;
  *"WITH changed"*) echo "\${FAKE_CHANGED:-1}" ;;
  *"SELECT payload_hash"*)
    n=$(cat "$FAKE_LOG.reads" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$FAKE_LOG.reads"
    if [ "$n" -ge 2 ] && [ -n "\${FAKE_HASH_AFTER:-}" ]; then echo "$FAKE_HASH_AFTER"; else echo "${HASH}"; fi ;;
  *UPDATE*|*DELETE*)
    n=$(cat "$FAKE_LOG.tries" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$FAKE_LOG.tries"
    answer=$(printf '%s' "\${FAKE_TRIES:-refuse,trigger,refuse,refuse}" | cut -d, -f"$n")
    case "$answer" in
      refuse) echo 'psql:<stdin>:1: ERROR:  permission denied for table ledger_events' >&2; exit 3 ;;
      trigger) echo 'psql:<stdin>:1: ERROR:  ledger_events is insert-only: UPDATE is refused' >&2; exit 3 ;;
      login) echo 'psql: error: FATAL:  password authentication failed for user "x"' >&2; exit 2 ;;
      other) echo 'psql:<stdin>:1: ERROR:  syntax error at or near "x"' >&2; exit 3 ;;
      ok) exit 0 ;;
    esac ;;
esac
exit 0
`;

interface Run {
  status: number | null;
  out: string;
  log: string;
}

function run(script: string, args: string[], fake: Record<string, string> = {}): Run {
  const root = mkdtempSync(path.join(tmpdir(), "tamper-"));
  mkdirSync(path.join(root, "infra", "scripts"), { recursive: true });
  mkdirSync(path.join(root, "bin"));
  copyFileSync(path.join(SCRIPTS, script), path.join(root, "infra", "scripts", script));
  writeFileSync(path.join(root, ".env"), "ONEPLEDGE_DB_PREFIX=onepledge_t\n");
  writeFileSync(
    path.join(root, "infra", ".env.stack"),
    `REGISTRY_DB_APP_PASSWORD=${APP_PASSWORD}\nREGISTRY_DB_OWNER_PASSWORD=${OWNER_PASSWORD}\n`,
  );
  writeFileSync(path.join(root, "bin", "docker"), FAKE_DOCKER);
  chmodSync(path.join(root, "bin", "docker"), 0o755);
  const log = path.join(root, "docker.log");
  writeFileSync(log, "");
  const result = spawnSync("bash", [path.join(root, "infra", "scripts", script), ...args], {
    encoding: "utf8",
    env: {
      PATH: `${path.join(root, "bin")}:/usr/bin:/bin`,
      FAKE_LOG: log,
      FAKE_PS: "c0ffee",
      COMPOSE_PROJECT_NAME: "elsewhere",
      NODE_ENV: "test",
      ...fake,
    },
  });
  return {
    status: result.status,
    out: result.stdout + result.stderr,
    log: readFileSync(log, "utf8"),
  };
}

const sentSql = (log: string) =>
  log
    .split("\n")
    .filter((line) => line.startsWith("STDIN "))
    .join("\n");

describe("tamper-try.sh", () => {
  it("exits 0 when all four attempts are refused and the event is unchanged", () => {
    const r = run("tamper-try.sh", []);
    expect(r.status, r.out).toBe(0);
    expect(r.out).toContain("4 of 4 attempts were refused");
    expect(r.out).toContain("permission denied for table ledger_events");
    expect(r.out).toContain("ledger_events is insert-only");
    const tries = r.log
      .split("\n")
      .filter((l) => l.startsWith("ARGS ") && l.includes(" -h 127.0.0.1"));
    expect(tries).toHaveLength(4);
    expect(tries.filter((l) => l.includes("-U onepledge_t_registry_app"))).toHaveLength(2);
    expect(tries.filter((l) => l.includes("-U onepledge_t_registry_owner"))).toHaveLength(2);
    expect(sentSql(r.log)).toContain(
      "UPDATE ledger_events SET payload_hash = repeat('0', 64) WHERE seq = 5",
    );
    expect(sentSql(r.log)).toContain("DELETE FROM ledger_events WHERE seq = 5");
  });

  it("exits 1 when one attempt goes through", () => {
    const r = run("tamper-try.sh", ["9"], { FAKE_TRIES: "refuse,refuse,ok,refuse" });
    expect(r.status).toBe(1);
    expect(r.out).toContain("NOT refused (psql exit 0)");
    expect(r.out).toContain("3 of 4 attempts were refused");
  });

  it("does not count a failed login or another error as a refusal", () => {
    for (const odd of ["login", "other"]) {
      const r = run("tamper-try.sh", [], { FAKE_TRIES: `refuse,refuse,refuse,${odd}` });
      expect(r.status, odd).toBe(1);
      expect(r.out).toContain("3 of 4 attempts were refused");
    }
  });

  it("exits 1 when the event changed, even if every attempt was refused", () => {
    const r = run("tamper-try.sh", [], { FAKE_HASH_AFTER: "0".repeat(64) });
    expect(r.status).toBe(1);
    expect(r.out).toContain("ledger seq 5 changed");
  });

  it("passes the role passwords only through the environment, never argv or output", () => {
    const r = run("tamper-try.sh", []);
    expect(r.status).toBe(0);
    for (const secret of [APP_PASSWORD, OWNER_PASSWORD]) {
      expect(r.log).not.toContain(secret);
      expect(r.out).not.toContain(secret);
    }
    const tries = r.log.split("\n");
    const index = tries.findIndex((l) => l.includes(" -h 127.0.0.1"));
    expect(tries[index]).toContain("exec -T -e PGPASSWORD postgres");
    expect(tries[index + 1]).toBe("PGPASSWORD_SET yes");
  });

  it("refuses a seq that is not a positive integer", () => {
    for (const bad of ["0", "-1", "5;DROP", "abc", "01"]) {
      expect(run("tamper-try.sh", [bad]).status, bad).toBe(2);
    }
  });
});

describe("tamper-force.sh", () => {
  it("makes one edit with the triggers off for its own transaction only, and prints the seq", () => {
    const r = run("tamper-force.sh", []);
    expect(r.status, r.out).toBe(0);
    expect(r.out).toContain("forced edit: ledger seq 7 payload_hash set to 64 zeros");
    expect(r.out).toContain("undo with infra/scripts/reset.sh");
    const edit = r.log.split("\n").find((l) => l.startsWith("STDIN BEGIN"));
    expect(edit).toBeDefined();
    const body = r.log.slice(r.log.indexOf("STDIN BEGIN"));
    expect(body).toMatch(
      /^STDIN BEGIN;\nSET LOCAL session_replication_role = replica;\nWITH changed AS \(\n {2}UPDATE ledger_events SET payload_hash = repeat\('0', 64\) WHERE seq = 7 RETURNING seq\n\)\nSELECT count\(\*\) FROM changed;\nCOMMIT;/,
    );
    expect(r.log).toContain("psql -U postgres -d onepledge_t_registry");
  });

  it("edits the seq it is given", () => {
    const r = run("tamper-force.sh", ["1919"]);
    expect(r.status).toBe(0);
    expect(r.out).toContain("forced edit: ledger seq 1919");
    expect(sentSql(r.log)).not.toContain("min(seq)");
  });

  it("refuses another Compose project, even when COMPOSE_PROJECT_NAME names one, and writes nothing", () => {
    const r = run("tamper-force.sh", [], { FAKE_LABEL: "onepledge" });
    expect(r.status).toBe(1);
    expect(r.out).toContain("not onepledge-stack; refused");
    expect(sentSql(r.log)).not.toContain("UPDATE");
  });

  it("refuses when the stack's postgres is not running, or has no registry database", () => {
    const fakes: Record<string, string>[] = [
      { FAKE_PS: "" },
      { FAKE_DB_EXISTS: "0" },
      { FAKE_FOUND: "0" },
    ];
    for (const fake of fakes) {
      const r = run("tamper-force.sh", [], fake);
      expect(r.status, JSON.stringify(fake)).toBe(1);
      expect(r.out).toContain("refused");
      expect(sentSql(r.log)).not.toContain("UPDATE");
    }
  });

  it("exits 1 when the edit did not change exactly one row", () => {
    const r = run("tamper-force.sh", [], { FAKE_CHANGED: "0" });
    expect(r.status).toBe(1);
    expect(r.out).toContain("changed 0 rows, expected 1");
  });

  it("refuses a seq that is not a positive integer", () => {
    for (const bad of [["0"], ["7 OR 1=1"], ["x"], ["1", "2"]]) {
      expect(run("tamper-force.sh", bad).status, bad.join(" ")).toBe(2);
    }
  });
});
