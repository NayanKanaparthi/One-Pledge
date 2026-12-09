# OnePledge layer 3: release rubric (FIXED)

Version 1.3, 2026-12-08. Version 1.1 holds the changes Vedant approved in the plan review (`SPEC_DECISIONS.md` decisions 31 and 38). Version 1.2 holds the re-check changes he approved: release procedure step 1, RC-11 and SC-04 (`SPEC_DECISIONS.md` decision 42). Version 1.3 says how RC-07 is run and gives the commands for RC-07 and RC-09 (`SPEC_DECISIONS.md` decision 157). This rubric is fixed. It is not edited to make a build pass. A change needs Vedant's written approval and a new version number, recorded in `SPEC_DECISIONS.md`.

The specification is `docs/layer3/SPEC.md` together with `docs/layer3/SPEC_DECISIONS.md` (D1 to D42). Contract files win on the wire. Release checklist lines are quoted from `docs/layer3/BUILD_PLAN_FULL.md` "Release checklist"; scene outcomes from its "The role-play" table.

## Rules of grading

1. Every line is mandatory and is graded PASS or FAIL. No partial credit.
2. A line passes only if the reviewer observes every statement in its pass condition, on screen or in command output. A sentence in a README is not evidence.
3. If a command cannot be run because the product lacks what it needs, the line fails.
4. The reviewer records PASS or FAIL, the commands run and the decisive output. A FAIL states what was expected, what was observed and where.
5. Layer 3 is released only when every line passes in one review on one commit, on a freshly started system (FULL "Release checklist": "on a freshly started system").
6. The reviewer does not modify product code.
7. In phase 4 the reviewer is not Vedant (FULL "Phases": "nobody signs off their own work").

## Reviewer setup

Fresh clone. Docker running. Then:

```
infra/scripts/up.sh
infra/scripts/reset.sh
```

Console at `http://localhost:3000`. Bank logins from `README.md` "Demo logins", password `DEMO_USER_PASSWORD` from `.env`. Operator password: read it from `infra/.env.stack`, where `infra/README.md` says; no doc gives the value (D20). Data set `var/data/full-20261117` on the host (D11, D33). Scene steps and banks per D11.

`make setup` is not needed for `up.sh`, `reset.sh` or `run-scenes.sh` unless `infra/README.md` states it as a prerequisite (D34). The release procedure's own tools (scorecard, raw value scan, REG-01, REG-04) need `make setup` on the host.

## Release procedure

The reviewer runs the lines in this order, on one commit (D32):

1. With no stack running and no volumes from a previous run (`infra/scripts/down.sh --volumes`): `infra/scripts/up.sh`, `e2e/run-scenes.sh`, `infra/scripts/health.sh` (RC-11, DL-02 axe results).
2. `infra/scripts/reset.sh`, then SC-01 to SC-08 in the console, in order, grading RC-01, RC-02, RC-04 and RC-05 from them. RC-10 runs after SC-06.
3. RC-09, while the stack is up and holds scenes 1 to 8.
4. SC-09 (RC-08), which ends with `reset.sh`.
5. RC-06, then `infra/scripts/reset.sh`. RC-07, then `infra/scripts/reset.sh`.
6. `infra/scripts/down.sh`. Then RC-03 and RC-12 with `make scorecard`, recorded as "layer 1 scorecard on the doubles". Never run it while the stack is up. If layer 1's PostgreSQL is not running, start it with `make db-up DOCKER=1` first.
7. RC-13, DL-01 and the keyboard part of DL-02, at any point.

### Commands

Run both from the repository root, with the Python environment of `make setup` active.

RC-09 (step 3). `infra/.env.stack` stores every value in single quotes (D50), so `STACK_PG_PORT` has to be unquoted before it goes into the URL:

```bash
PG_ADMIN_URL="postgresql://postgres@127.0.0.1:$(sed -n 's/^STACK_PG_PORT=//p' infra/.env.stack | tr -d "'\"\n")/postgres" python3 registry/scripts/scan_raw_values.py --data-dir var/data/full-20261117 onepledge_registry onepledge_kh1 onepledge_kh2
```

RC-07 (step 5). The layer 2 race test starts its own registry on a scratch database, so it cannot be pointed at the stack's registry. This command runs the test's race code (`registry/tests/test_concurrent_pledges.py`) against the stack's registry on port 8400, with the three banks' registry keys from `.env`. It prints no key.

```bash
PYTHONPATH=registry/tests python3 - <<'EOF'
from pathlib import Path

import test_concurrent_pledges as test

env = dict(line.split("=", 1) for line in Path(".env").read_text().splitlines() if "=" in line)
keys = [env[f"BANK_{code}_REGISTRY_API_KEY"].strip("'\"") for code in ("HARBOR", "NORTHGATE", "CALDER")]
expected = [("CONFLICT", "EXACT", "ASSET"), ("LOCKED", None, None)]
good = 0
for number in range(test.ROUNDS):
    first, second = test.PAIRS[number % len(test.PAIRS)]
    answers = test.race(8400, (keys[first], keys[second]), test.new_item())
    results = sorted(
        (r["result"], r.get("match_kind"), r.get("match_basis"))
        for _, body in answers
        for r in body.get("results", [])
    )
    good += [status for status, _ in answers] == [201, 201] and results == expected
print(f"{good} of {test.ROUNDS} rounds: one LOCKED and one CONFLICT")
raise SystemExit(0 if good == test.ROUNDS else 1)
EOF
```

---

## 1. Release checklist

| ID | Checklist line | Procedure | PASS when |
|---|---|---|---|
| RC-01 | The same loan sent by two banks alerts both, and neither sees the other's name or list. | Run scenes 1 to 3 in the console (SC-01 to SC-03). Open the alert of one shared loan as Harbor analyst and as Northgate analyst. | Each bank shows one alert on its own loan, Harbor role `HOLDER`, Northgate role `CLAIMANT`. Neither page text contains the other bank's name, member id or loan list. |
| RC-02 | A copy with one car ID character or the amount changed is flagged as likely, with the fields that agreed. | SC-04. | One alert with `match_kind` `LIKELY` and `match_basis` `ASSET`, and one with `match_kind` `LIKELY` and `match_basis` `FIELDS`. Each shows a non-empty list of fields that agreed and `explanation_text`. |
| RC-03 | Honest look-alikes raise no alert: one borrower with two cars, a refinanced loan, a loan moved after release. | Release procedure step 6: stop the stack with `infra/scripts/down.sh`, then run `make scorecard`, recorded as "layer 1 scorecard on the doubles" (D32). Not run while the stack is up. | The scorecard reports 0 false alarms for the three look-alike kinds. |
| RC-04 | An invented loan with no title is stopped inside the bank and nothing is sent. | SC-05. | Held loans show a failed title check, an empty token list and no registry request in lineage; tape `items_submitted` excludes `loans_held_local`. |
| RC-05 | After a release, another bank locks that loan with no alert. | SC-07. | Released loans are `RELEASED` at Harbor; the same cars are `LOCKED` at Northgate (S12) or Harbor (S13); alert totals at all three banks are unchanged from before the release. |
| RC-06 | The same request sent twice produces one set of locks and the same certificate. | Layer 2 procedure, run at release check (release procedure step 5): `docs/layer2/RUBRIC.md` REG-01 against the layer 3 stack's registry, with Harbor's registry key from `.env`. Then `infra/scripts/reset.sh`. | REG-01's pass condition holds: 201, then 200 with `Idempotent-Replay: true` and a byte-identical body, then 409; the ledger event count does not grow on the second call. |
| RC-07 | Two banks submitting the same loan at the same instant, 100 times over, get exactly one lock every time. | Layer 2 procedure, run at release check (release procedure step 5): the race code of the layer 2 race test (`docs/layer2/RUBRIC.md` REG-04) against the layer 3 stack's registry, with the RC-07 command under "Commands". Then `infra/scripts/reset.sh`. The test itself, on its own scratch registry, runs inside `make ci` (RC-13). SC-08 is graded in step 2. | The command reports 100 of 100 rounds with one `LOCKED` and one `CONFLICT` and exits 0. The test passed in `make ci`. SC-08 passes. |
| RC-08 | The database refuses an update or delete on the ledger. A change forced by an administrator makes verification fail, and the auditor screen shows where. | SC-09. | `tamper-try.sh` prints four refusals. After `tamper-force.sh`, the Auditor screen's verify shows status BROKEN and marks the seq the script printed. |
| RC-09 | An automated scan finds no car ID, name, amount or date in the registry or key holder databases. | Release procedure step 3, after SC-08 and before any reset: the RC-09 command under "Commands", which runs `registry/scripts/scan_raw_values.py` on the three layer 2 databases named in `infra/README.md` (D32). | The script exits 0 and reports no hit in any of the three databases. |
| RC-10 | A Bank B login cannot read Bank A's loans or alerts. The operator login sees codes only. | `npx playwright test cross-bank operator-scan` in `e2e/` after scenes 1 to 6. | Both pass: the Northgate login on a Harbor loan URL shows not found and no loan field; the Northgate login on a Harbor alert URL shows not found and no alert field; the operator page and its `/api/registry/` responses contain no VIN pattern and no S08 amount. |
| RC-11 | On a fresh laptop, one command starts everything and one script runs all nine scenes. | Release procedure step 1. With no stack running and no volumes from a previous run (`infra/scripts/down.sh --volumes`), and without `make setup`, unless `infra/README.md` states it as a prerequisite (D34): `infra/scripts/up.sh`, then `e2e/run-scenes.sh`. | Both exit 0; `infra/scripts/health.sh` exits 0; the Playwright report lists nine scene specs passed. |
| RC-12 | The scorecard reports, as measured numbers, how many planted cases were caught and how many false alarms were raised. Every planted exact copy is caught. | The same run as RC-03: release procedure step 6, with the stack stopped, recorded as "layer 1 scorecard on the doubles" (D32). | The output has caught and false-alarm counts, and exact copies caught equals exact copies planted. |
| RC-13 | CI is green: lint, types, tests, contract check. | Open the GitHub Actions run for the reviewed commit. | Jobs `python` (`make ci`), `console` and `e2e` all succeeded. |

---

## 2. Scenes

| ID | Scene | Procedure | PASS when (outcome quoted from FULL) |
|---|---|---|---|
| SC-01 | 1 Joining | Upload S01 to S05 as each bank's analyst, from the console. | "Loans move through clean, check, scramble, lock. A signed certificate appears": the progress screen shows each stage reached in order, ends `COMPLETED`, and a certificate for that submission is listed. |
| SC-02 | 2 Honest pledge | Upload S06 and S07 as Harbor analyst. | "All clean. Certificate issued. Harbor funds": the tape items show no `CONFLICT`, the certificate detail opens, and for each tape the counts summed over all the submission's certificates equal the tape counts: `checked` = `items_submitted`, `locked` = `items_locked`, `held` = `items_conflict`, `released` = `items_released`, `rejected` = `items_rejected` (`CertificateSummary`, `TapeCounts`; D38). ("Harbor funds" is narration, D17.) |
| SC-03 | 3 Double pledge | Upload S08 as Northgate analyst; open alerts in a Harbor and a Northgate window. | "An alert on both banks' screens, each about its own loan. Neither names the other bank": RC-01's pass condition holds. |
| SC-04 | 4 Disguised copy | Upload S09 as Calder analyst (D11); open both likely alerts, the one with `match_basis` ASSET and the one with `match_basis` FIELDS. | "Likely match", with the fields that agreed and a plain-words explanation: one alert with `match_kind` LIKELY and `match_basis` ASSET and one with `match_kind` LIKELY and `match_basis` FIELDS, each with `kinds_matched` listed and `explanation_text` shown. |
| SC-05 | 5 Invented loan | Upload S10 as Harbor analyst (D11); filter loans `HELD_LOCAL`; open a lineage. | "Loans with no title, stopped inside the bank. The registry never received them": RC-04's pass condition holds. |
| SC-06 | 6 What OnePledge sees | Log in as operator; search a VIN from the S08 tape. | "Codes only. The search finds nothing": the ledger and latest checkpoint show, no VIN or amount is on the page, and the search shows 0 hits. |
| SC-07 | 7 Release | As `officer@harbor.example`, release the S11 loans (D22); upload S12 at Northgate and S13 at Harbor. | "Locked for Northgate with no alert": RC-05's pass condition holds. |
| SC-08 | 8 Race | In two windows, Harbor analyst and Calder analyst upload S14 and S15 at the same moment (D5, D11). | "Exactly one lock, one conflict": for every raced loan, one bank shows `LOCKED` and the other `CONFLICT`. |
| SC-09 | 9 Tamper | Run `infra/scripts/tamper-try.sh`; run `infra/scripts/tamper-force.sh`; as `admin@harbor.example` press Verify on the Auditor screen; then `reset.sh` and verify again. | "The database refuses. On a copy with a forced edit, verify fails and points at the entry" (the edit is on the demo registry, D7): four refusals; verify BROKEN with the printed seq marked; after reset, verify OK. |

---

## 3. Delivery

| ID | Requirement | Procedure | PASS when |
|---|---|---|---|
| DL-01 | G7: a demo script, a threat model and a recorded backup video procedure exist (SPEC 1.1 G7, 11). | Open `docs/DEMO_SCRIPT.md` and `docs/THREAT_MODEL.md`. | `DEMO_SCRIPT.md` covers all nine scenes with who logs in, what they click and what the room sees, says each difference from FULL aloud, gives recovery with `reset.sh`, and has a backup video procedure. `THREAT_MODEL.md` has FULL's threat table and the layer 3 rows of SPEC 11. Neither contains a secret or password value. |
| DL-02 | Accessibility: release quality, owner's choice (D40). | The axe results in the Playwright report of release procedure step 1. Then, by keyboard alone, the main action of each scene page (upload, open alert, review, release, operator search, verify). | axe reports no violation on any scene page, and every listed action completes by keyboard alone. |
