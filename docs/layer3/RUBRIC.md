# OnePledge layer 3: release rubric (FIXED)

Version 1.0, 2026-12-06. This rubric is fixed. It is not edited to make a build pass. A change needs Vedant's written approval and a new version number, recorded in `SPEC_DECISIONS.md`.

The specification is `docs/layer3/SPEC.md` together with `docs/layer3/SPEC_DECISIONS.md` (D1 to D30). Contract files win on the wire. Release checklist lines are quoted from `docs/layer3/BUILD_PLAN_FULL.md` "Release checklist"; scene outcomes from its "The role-play" table.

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

Console at `http://localhost:3000`. Bank logins from `README.md` "Demo logins", password `DEMO_USER_PASSWORD` from `.env`. Operator password from `infra/README.md`. Data set `var/data/full-20261117` (D11). Scene steps and banks per D11.

---

## 1. Release checklist

| ID | Checklist line | Procedure | PASS when |
|---|---|---|---|
| RC-01 | The same loan sent by two banks alerts both, and neither sees the other's name or list. | Run scenes 1 to 3 in the console (SC-01 to SC-03). Open the alert of one shared loan as Harbor analyst and as Northgate analyst. | Each bank shows one alert on its own loan, Harbor role `HOLDER`, Northgate role `CLAIMANT`. Neither page text contains the other bank's name, member id or loan list. |
| RC-02 | A copy with one car ID character or the amount changed is flagged as likely, with the fields that agreed. | SC-04. | The alert shows `LIKELY`, a non-empty list of fields that agreed, and `explanation_text`. |
| RC-03 | Honest look-alikes raise no alert: one borrower with two cars, a refinanced loan, a loan moved after release. | After `e2e/run-scenes.sh`, run `make scorecard` (layer 1). | The scorecard reports 0 false alarms for the three look-alike kinds. |
| RC-04 | An invented loan with no title is stopped inside the bank and nothing is sent. | SC-05. | Held loans show a failed title check, an empty token list and no registry request in lineage; tape `items_submitted` excludes `loans_held_local`. |
| RC-05 | After a release, another bank locks that loan with no alert. | SC-07. | Released loans are `RELEASED` at Harbor; the same cars are `LOCKED` at Northgate; alert totals at all three banks are unchanged from before the release. |
| RC-06 | The same request sent twice produces one set of locks and the same certificate. | Run the procedure of `docs/layer2/RUBRIC.md` REG-01 against the layer 3 stack's registry, with Harbor's registry key from `.env`. | REG-01's pass condition holds: 201, then 200 with `Idempotent-Replay: true` and a byte-identical body, then 409; the ledger event count does not grow on the second call. |
| RC-07 | Two banks submitting the same loan at the same instant, 100 times over, get exactly one lock every time. | Run the layer 2 race test (`docs/layer2/RUBRIC.md` REG-04). Then SC-08 once in the console. | REG-04 reports 100 of 100 rounds with one `LOCKED` and one `CONFLICT`. SC-08 passes. |
| RC-08 | The database refuses an update or delete on the ledger. A change forced by an administrator makes verification fail, and the auditor screen shows where. | SC-09. | `tamper-try.sh` prints four refusals. After `tamper-force.sh`, the Auditor screen's verify shows status BROKEN and marks the seq the script printed. |
| RC-09 | An automated scan finds no car ID, name, amount or date in the registry or key holder databases. | Run the layer 2 scan (`docs/layer2/RUBRIC.md` PR-05) on the layer 3 stack's databases after `e2e/run-scenes.sh`, with a VIN, borrower, amount and date from the S08 tape. | No match in any of the three databases. |
| RC-10 | A Bank B login cannot read Bank A's loans or alerts. The operator login sees codes only. | `npx playwright test cross-bank operator-scan` in `e2e/` after scenes 1 to 6. | Both pass: the Northgate login on a Harbor loan URL shows not found and no loan field; the operator page and its `/api/registry/` responses contain no VIN pattern and no S08 amount. |
| RC-11 | On a fresh laptop, one command starts everything and one script runs all nine scenes. | On a machine with no previous stack: `infra/scripts/up.sh`, then `e2e/run-scenes.sh`. | Both exit 0; `infra/scripts/health.sh` exits 0; the Playwright report lists nine scene specs passed. |
| RC-12 | The scorecard reports, as measured numbers, how many planted cases were caught and how many false alarms were raised. Every planted exact copy is caught. | `make scorecard` (layer 1). | The output has caught and false-alarm counts, and exact copies caught equals exact copies planted. |
| RC-13 | CI is green: lint, types, tests, contract check. | Open the GitHub Actions run for the reviewed commit. | Jobs `python` (`make ci`), `console` and `e2e` all succeeded. |

---

## 2. Scenes

| ID | Scene | Procedure | PASS when (outcome quoted from FULL) |
|---|---|---|---|
| SC-01 | 1 Joining | Upload S01 to S05 as each bank's analyst, from the console. | "Loans move through clean, check, scramble, lock. A signed certificate appears": the progress screen shows each stage reached in order, ends `COMPLETED`, and a certificate for that submission is listed. |
| SC-02 | 2 Honest pledge | Upload S06 and S07 as Harbor analyst. | "All clean. Certificate issued. Harbor funds": the tape items show no `CONFLICT`, the certificate detail opens and its counts equal the tape counts. ("Harbor funds" is narration, D17.) |
| SC-03 | 3 Double pledge | Upload S08 as Northgate analyst; open alerts in a Harbor and a Northgate window. | "An alert on both banks' screens, each about its own loan. Neither names the other bank": RC-01's pass condition holds. |
| SC-04 | 4 Disguised copy | Upload S09 as Calder analyst (D11); open a likely alert. | "Likely match", with the fields that agreed and a plain-words explanation: `match_kind` LIKELY, `kinds_matched` listed, `explanation_text` shown. |
| SC-05 | 5 Invented loan | Upload S10 as Harbor analyst (D11); filter loans `HELD_LOCAL`; open a lineage. | "Loans with no title, stopped inside the bank. The registry never received them": RC-04's pass condition holds. |
| SC-06 | 6 What OnePledge sees | Log in as operator; search a VIN from the S08 tape. | "Codes only. The search finds nothing": the ledger and latest checkpoint show, no VIN or amount is on the page, and the search shows 0 hits. |
| SC-07 | 7 Release | As `officer@harbor.example`, release the S11 loans (D22); upload S12 at Northgate and S13 at Harbor. | "Locked for Northgate with no alert": RC-05's pass condition holds. |
| SC-08 | 8 Race | In two windows, Harbor analyst and Calder analyst upload S14 and S15 at the same moment (D5, D11). | "Exactly one lock, one conflict": for every raced loan, one bank shows `LOCKED` and the other `CONFLICT`. |
| SC-09 | 9 Tamper | Run `infra/scripts/tamper-try.sh`; run `infra/scripts/tamper-force.sh`; as `admin@harbor.example` press Verify on the Auditor screen; then `reset.sh` and verify again. | "The database refuses. On a copy with a forced edit, verify fails and points at the entry" (the edit is on the demo registry, D7): four refusals; verify BROKEN with the printed seq marked; after reset, verify OK. |
