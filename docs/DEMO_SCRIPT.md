# OnePledge demo script

A 5-minute demo, live, from real logins: the problem, scene 3 live, then scenes 4, 6 and 9, and a close. All data is invented: datagen's seed 20261117, profile full (`docs/layer3/SPEC_DECISIONS.md` decision 11). "D n" below is entry n of that file. The full nine-scene script, with every scene and its restart line, is the appendix.

One laptop, one browser window, one terminal at the repository root. Open the console at `http://localhost:3000`, never `127.0.0.1:3000`: the banks accept only the first.

## Staging, before presenting

Do these in order, in the last 10 minutes before you start: a bank sign-in lasts 15 minutes.

1. Put the stack at the start of scene 3 (scenes 1 and 2 replayed):

   ```bash
   infra/scripts/reset.sh
   ```

   ```bash
   infra/scripts/replay-to.sh S07
   ```

   The first ends with `reset: the stack is at the start of scene 1`; the second checks that S01 to S07 are COMPLETED and nothing else exists.

2. Sign in five tabs, one empty tab (Cmd+T) per login, in this order. Copy the password first; paste it, never retype it.

   Every bank login:

   ```bash
   sed -n 's/^DEMO_USER_PASSWORD=//p' .env | tr -d "'\"\n" | pbcopy
   ```

   The operator:

   ```bash
   sed -n 's/^OPERATOR_PASSWORD=//p' infra/.env.stack | tr -d "'\"\n" | pbcopy
   ```

   | Tab | Page | Bank | Email or password | Leave it on |
   |---|---|---|---|---|
   | 1 | `http://localhost:3000/login` | Northgate | `analyst@northgate.example`, `DEMO_USER_PASSWORD` | Tapes |
   | 2 | `http://localhost:3000/login` | Harbor | `analyst@harbor.example`, `DEMO_USER_PASSWORD` | Alerts |
   | 3 | `http://localhost:3000/login` | Calder | `analyst@calder.example`, `DEMO_USER_PASSWORD` | Tapes |
   | 4 | `http://localhost:3000/operator` | none | operator password, `OPERATOR_PASSWORD` | What OnePledge sees |
   | 5 | `http://localhost:3000/login` | Harbor | `admin@harbor.example`, `DEMO_USER_PASSWORD` | Auditor |

   Open a sixth tab on `http://localhost:3000/login` and leave the product preview playing: the talk starts there.

3. In the terminal, type the tamper command and do not press Return:

   ```bash
   infra/scripts/tamper-force.sh
   ```

4. Clear the clipboard so no password is left on it:

   ```bash
   pbcopy < /dev/null
   ```

Tape files are in `var/data/full-20261117/tapes/<BANK>/`. In the file chooser, press Cmd+Shift+G and paste the folder.

## The 5 minutes

### 0:00 The problem (30 seconds)

**Tab 6**, the sign-in page. The preview plays the story by itself; press pause on a step to dwell on it.

**Say:** a lender pledges car loans to banks as collateral. Nothing stops it pledging the same car to two banks, and no bank will show its loan book to another to check. OnePledge lets every bank check every car against all the others while each bank sees only its own loans, and the registry sees only scrambled codes.

### 0:30 Scene 3, live: the double pledge (90 seconds)

**Tab 1**, Northgate analyst. Upload: facility NORTHGATE-SUMMIT, kind PLEDGE, as-of date 2026-10-22, file `NORTHGATE/S08_NORTHGATE-SUMMIT_PLEDGE.csv`, **Upload tape**.

1. The progress page follows the stages: clean, check, scramble, lock, a signed certificate. At COMPLETED it shows "Tape completed" and the counts.
2. **Tab 3**, Calder analyst: start scene 4's upload now so it runs while you talk. Facility CALDER-SUMMIT, kind PLEDGE, as-of date 2026-10-29, file `CALDER/S09_CALDER-SUMMIT_PLEDGE.csv`, **Upload tape**.
3. **Tab 1**: Alerts, open the top alert. Its role is CLAIMANT. Click its loan, select the VIN and copy it (Cmd+C).
4. **Tab 2**, Harbor analyst: Loans, paste the VIN into "VINs, one per line", **Search**, open the loan, then its alert. Its role is HOLDER.

**The room sees:** an alert on both banks' screens, each about its own loan. Neither names the other bank.

**Say:** the same car, two banks. Each learns only that its own loan is claimed: no bank name, no loan id of the other, no list. Keep the VIN on the clipboard for scene 6.

### 2:00 Scene 4: the disguised copy (50 seconds)

**Tab 3**, Calder analyst, on the S09 progress page (D11: Calder, not Northgate, holds the disguised copies).

1. Point at the counts: 150 loans sent, 90 locked, 60 conflict. Under the Conflict count, click "Show the loans": the Loans screen opens on this tape's conflicting loans.
2. Alerts. The "Match" column reads LIKELY with ASSET or FIELDS. Open one of each (FIELDS may be on the second page).

**The room sees:** "Likely match", the fields that agreed and did not, and a plain-words explanation.

**Say:** ASSET is the same car with an amount or date changed. FIELDS is a changed car ID where the borrower, amounts and dates still agree. The registry decides the match; the bank words the explanation; the console only shows both. AI never decides.

### 2:50 Scene 6: what OnePledge sees (50 seconds)

**Tab 4**, the operator.

1. Show the latest checkpoint and the ledger events: codes, hashes and registry ids.
2. Paste the VIN from scene 3 into "Search". It reads "0 of N events contain the typed text." If the clipboard moved on:

   ```bash
   sed -n '3p' var/data/full-20261117/tapes/NORTHGATE/S08_NORTHGATE-SUMMIT_PLEDGE.csv | cut -d, -f2 | tr -d '\r\n' | pbcopy
   ```

3. Search `LOCK_ACQUIRED`, to show that the search does find things.

**Say:** this is everything OnePledge holds. It cannot turn a code back into a car, a borrower or an amount. The search looks only at the fetched events, which is the whole ledger at demo size (D3).

### 3:40 Scene 9: someone edits history (60 seconds)

1. **Terminal**: press Return on `infra/scripts/tamper-force.sh`. It forces one edit past the database's guards, as an administrator, and prints the ledger seq it changed.
2. **Tab 5**, Harbor ADMIN, the auditor (D9): **Verify now**.

**The room sees:** the registry chain BROKEN, and the ledger headers around the entry with the printed seq marked FIRST BAD ENTRY.

**Say:** the bank recomputed the whole chain from seq 1 and compared it with the signed checkpoints it holds; the console only shows its answer. The forced edit is on the demo registry itself, because the bank verifies the live registry (D7). The ledger's own guards refuse every ordinary edit: `infra/scripts/tamper-try.sh` shows four refusals, if there is time.

### 4:40 Close (20 seconds)

**Say:** every car pledged once; no bank shows its loan book; the registry holds only codes; and any change to its history is caught. Questions the room may ask are answered in `docs/THREAT_MODEL.md`.

**Right after the demo**, undo the forced edit. The registry stays edited until you do, and a bank that stores a failed checkpoint stops submitting until its data is reset:

```bash
infra/scripts/reset.sh
```

### If something goes wrong

| Problem | Do |
|---|---|
| A tab is back on the sign-in page | Sign in again: the 15 minutes ran out |
| S08 or S09 is refused as `TAPE_DUPLICATE` | It is already in: open it from Tapes |
| The wrong file, facility or kind was uploaded | Say so, and move on to the next scene from the appendix's state |
| Anything else | Play the backup video (appendix) |

## Appendix: the full nine-scene script

The complete role-play, each scene from a real login (`docs/layer3/BUILD_PLAN_FULL.md` "The role-play"), for a long session, the rehearsal and the release check.

### Who plays whom

| Person | Plays | Logins |
|---|---|---|
| Nayan | Harbor Bank: analyst, then credit officer in scene 7 | `analyst@harbor.example`, `officer@harbor.example` |
| Shreyas | Northgate Bank and Calder Credit Fund analysts | `analyst@northgate.example`, `analyst@calder.example` |
| Vedant | OnePledge operator, then auditor; runs the terminal | operator password, `admin@harbor.example` |

Whoever is free plays Summit Auto Finance, the lender, and "hands over" each file.

### Before the room fills

Start the stack, check it, and put it at the start of scene 1.

```bash
infra/scripts/up.sh
```

```bash
infra/scripts/health.sh
```

```bash
infra/scripts/reset.sh
```

`reset.sh` ends with `reset: the stack is at the start of scene 1`.

Browser rules:

- Open the console at `http://localhost:3000`, never `127.0.0.1:3000`: the banks accept only the first.
- One empty tab (Cmd+T) per login. Do not duplicate a tab: a login belongs to its tab.
- A bank sign-in lasts 15 minutes. Sign in just before you need it. A tab that returns to the sign-in page has simply expired.
- Each bank counts its own wrong passwords. 5 for one email stop that email, and 20 at one bank stop every login at that bank only, for up to 15 minutes. Paste, do not retype.
- In the file chooser, press Cmd+Shift+G and paste the folder.

Passwords are never written here or shown on screen. Copy the one you need to the clipboard.

Every bank login:

```bash
sed -n 's/^DEMO_USER_PASSWORD=//p' .env | tr -d "'\"\n" | pbcopy
```

The operator:

```bash
sed -n 's/^OPERATOR_PASSWORD=//p' infra/.env.stack | tr -d "'\"\n" | pbcopy
```

Tape files are in `var/data/full-20261117/tapes/<BANK>/`.

**To upload a tape** (every scene that says "upload"): Tapes, choose the facility and the kind (neither has a default), type the as-of date, choose the file, Upload. The progress page follows the bank until COMPLETED.

### Differences from the plan, said aloud

Say each of these when its scene comes.

| Scene | The plan says | What we do, and why |
|---|---|---|
| 2 | "Harbor funds" | Funding is our narration. No endpoint records it (D17) |
| 4, 5 | Northgate analyst | Calder shows the disguised copies and Harbor the invented loans, following the data set (D11) |
| 6 | The operator searches the registry | The operator reads the ledger through this console and the search filters what was fetched. There is no cases view (D3) |
| 7 | Harbor analyst releases | Harbor's credit officer releases. The bank allows only that role (D4) |
| 8 | The operator presses a race button | Two real bank logins upload at once. There is no race endpoint (D5) |
| 9 | The auditor | The auditor is a bank ADMIN login (D9) |
| 9 | "On a copy with a forced edit" | The forced edit is on the demo registry, and a reset undoes it (D7) |

### Scene 1: a bank joins

**Who:** Nayan (Harbor analyst), then Shreyas (Northgate analyst, Calder analyst). Sign in at `http://localhost:3000`: pick the bank, type the email, paste the password, Sign in.

Upload, in order, all with kind BACK_BOOK and as-of date 2026-09-30:

| Step | Login | Facility | File |
|---|---|---|---|
| S01 | `analyst@harbor.example` | HARBOR-SUMMIT | `HARBOR/S01_HARBOR-SUMMIT_BACK_BOOK.csv` |
| S02 | `analyst@harbor.example` | HARBOR-LAKESIDE | `HARBOR/S02_HARBOR-LAKESIDE_BACK_BOOK.csv` |
| S03 | `analyst@northgate.example` | NORTHGATE-SUMMIT | `NORTHGATE/S03_NORTHGATE-SUMMIT_BACK_BOOK.csv` |
| S04 | `analyst@northgate.example` | NORTHGATE-LAKESIDE | `NORTHGATE/S04_NORTHGATE-LAKESIDE_BACK_BOOK.csv` |
| S05 | `analyst@calder.example` | CALDER-SUMMIT | `CALDER/S05_CALDER-SUMMIT_BACK_BOOK.csv` |

Slow down on S01: open Facilities first (both Harbor lines are empty), then upload.

**The room sees:** "Loans move through clean, check, scramble, lock. A signed certificate appears". S01 has 1097 rows, 1091 locked, and three certificates the bank verified.

**Say:** raw rows stay in the bank; only scrambled codes reach the registry. Harbor and Northgate already see some alerts from the loans they brought with them.

**Restart here:**

```bash
infra/scripts/reset.sh
```

### Scene 2: an honest pledge

**Who:** Summit hands over two files; Nayan uploads them as `analyst@harbor.example`. Kind PLEDGE, as-of date 2026-10-15.

| Step | Facility | File |
|---|---|---|
| S06 | HARBOR-LAKESIDE | `HARBOR/S06_HARBOR-LAKESIDE_PLEDGE.csv` |
| S07 | HARBOR-SUMMIT | `HARBOR/S07_HARBOR-SUMMIT_PLEDGE.csv` |

On each progress page, open "Row outcomes and certificate counts", then a certificate id.

**The room sees:** "All clean. Certificate issued. Harbor funds". No conflict: S06 locks 200 loans; S07 locks 160 and rejects 5 rows in cleaning, each with its reason. The certificate counts beside the tape counts agree.

**Say:** the bank checked the certificate's signature; the screen shows its answer. "Harbor funds" is our narration (D17).

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S05
```

### Scene 3: the double pledge

**Who:** Summit hands Northgate a file; Shreyas uploads as `analyst@northgate.example`. Nayan has a Harbor analyst tab open on Alerts.

| Step | Facility | Kind | As-of date | File |
|---|---|---|---|---|
| S08 | NORTHGATE-SUMMIT | PLEDGE | 2026-10-22 | `NORTHGATE/S08_NORTHGATE-SUMMIT_PLEDGE.csv` |

Clicks:

1. When S08 is COMPLETED, open Alerts at Northgate and reload Alerts at Harbor. Each list grows; the new rows arrive within a few seconds.
2. Northgate: open the top alert. Its role is CLAIMANT. Click its loan, then select the VIN on the loan page and copy it (Cmd+C).
3. Harbor: Loans, paste the VIN into "VINs, one per line", Search, open the loan, then its alert. Its role is HOLDER.
4. Put the two alert pages side by side.
5. Northgate: Start review.

**The room sees:** "An alert on both banks' screens, each about its own loan. Neither names the other bank".

**Say:** the same car, two banks. Each learns only that its own loan is claimed. No bank name, no loan id of the other, no list. Keep the VIN on the clipboard for scene 6.

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S07
```

### Scene 4: the disguised copy

**Who:** Shreyas, as `analyst@calder.example` (not Northgate; D11).

| Step | Facility | Kind | As-of date | File |
|---|---|---|---|---|
| S09 | CALDER-SUMMIT | PLEDGE | 2026-10-29 | `CALDER/S09_CALDER-SUMMIT_PLEDGE.csv` |

Then Alerts. The "Match" column reads LIKELY with ASSET or FIELDS. Open one of each (FIELDS may be on the second page). On the progress page, "Show the loans" under the Conflict count opens this tape's conflicting loans.

**The room sees:** "Likely match", with the fields that agreed and a plain-words explanation. The tape shows 150 loans sent, 90 locked, 60 conflict.

**Say:** ASSET is the same car with an amount or date changed. FIELDS is a changed car ID where the borrower, amounts and dates still agree. The registry decides the match; the bank words the explanation; the console only shows both. AI never decides.

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S08
```

### Scene 5: the invented loan

**Who:** Nayan, as `analyst@harbor.example` (D11).

| Step | Facility | Kind | As-of date | File |
|---|---|---|---|---|
| S10 | HARBOR-SUMMIT | PLEDGE | 2026-11-05 | `HARBOR/S10_HARBOR-SUMMIT_PLEDGE.csv` |

Clicks:

1. On the progress page, point at the counts: 190 loans accepted, 75 held in the bank, 115 sent to the registry.
2. Loans, State HELD_LOCAL.
3. Copy one invented loan's VIN:

   ```bash
   sed -n '12p' var/data/full-20261117/tapes/HARBOR/S10_HARBOR-SUMMIT_PLEDGE.csv | cut -d, -f2 | tr -d '\r\n' | pbcopy
   ```

4. Paste it into "VINs, one per line", Search, open the loan.

**The room sees:** "Loans with no title, stopped inside the bank. The registry never received them": TITLE_EXISTS FAIL, "Registry request: none", and no registry codes for the loan.

**Say:** 30 of the 75 held loans have no title at all. The others fail the lienholder or payment check. None left the bank: 115 sent plus 75 held makes the 190 accepted.

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S09
```

### Scene 6: what OnePledge sees

**Who:** Vedant, the operator. New tab, `http://localhost:3000/operator`, paste the operator password, Sign in.

Clicks:

1. Show the latest checkpoint and the ledger events.
2. Paste a VIN from scene 3 into "Search", above the ledger events. If the clipboard moved on:

   ```bash
   sed -n '3p' var/data/full-20261117/tapes/NORTHGATE/S08_NORTHGATE-SUMMIT_PLEDGE.csv | cut -d, -f2 | tr -d '\r\n' | pbcopy
   ```

3. Then search `LOCK_ACQUIRED`, to show that the search does find things.

**The room sees:** "Codes only. The search finds nothing": 0 events contain the VIN.

**Say:** this is everything OnePledge holds: codes, hashes and registry ids. The search looks only at the events on this page's list, which is the whole ledger at demo size.

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S10
```

### Scene 7: release, then pledge again

**Who:** Nayan as `officer@harbor.example` (the credit officer, not the analyst; D4), then Shreyas (Northgate analyst) and Nayan (Harbor analyst).

First note the three banks' alert totals on their Alerts screens (75, 65 and 60 in a straight run).

Copy the VINs of Summit's release list:

```bash
awk -F, 'NR>1 {print $2}' var/data/full-20261117/tapes/HARBOR/S11_HARBOR-SUMMIT_RELEASE.csv | tr -d '\r' | pbcopy
```

Release, as the officer:

1. Loans, paste into "VINs, one per line", Search. It reads "60 loans found".
2. "Select all found".
3. In the release panel under the table: facility HARBOR-SUMMIT, as-of date 2026-11-12, **Release selected loans**.
4. The console asks to confirm the count, facility and date. Press **Confirm release**.

The RELEASE submission reaches COMPLETED with 60 released. Then pledge the same cars again, kind PLEDGE, as-of date 2026-11-13:

| Step | Login | Facility | File |
|---|---|---|---|
| S12 | `analyst@northgate.example` | NORTHGATE-SUMMIT | `NORTHGATE/S12_NORTHGATE-SUMMIT_PLEDGE.csv` |
| S13 | `analyst@harbor.example` | HARBOR-SUMMIT | `HARBOR/S13_HARBOR-SUMMIT_PLEDGE.csv` |

**The room sees:** "Locked for Northgate with no alert": S12 and S13 have 0 conflicts, and the three alert totals are unchanged.

**Say:** releasing is a deliberate step by a second role, with a confirm before anything is sent. 45 of the released cars move to Northgate and 15 go back to Harbor.

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S10
```

### Scene 8: the race

**Who:** Nayan (`analyst@harbor.example`) and Shreyas (`analyst@calder.example`), two browser windows side by side. Kind PLEDGE, as-of date 2026-11-16.

| Step | Facility | File |
|---|---|---|
| S14 | HARBOR-SUMMIT | `HARBOR/S14_HARBOR-SUMMIT_PLEDGE.csv` |
| S15 | CALDER-SUMMIT | `CALDER/S15_CALDER-SUMMIT_PLEDGE.csv` |

Clicks:

1. Fill both forms completely. Do not press Upload yet.
2. Count down, then press both Upload buttons, one right after the other.
3. In each window open "Row outcomes and certificate counts". Under "Outcome by loan state", one bank shows conflicts.
4. There, open "Show the loans" for Conflict, copy a VIN, and search it in the other window: that bank shows it LOCKED.

**The room sees:** "Exactly one lock, one conflict", for each of the 10 cars both tapes carry.

**Say:** the clicks are near-simultaneous, not the same instant. It does not matter: the registry holds one unique lock per car, so there is exactly one lock either way. Which bank wins is not fixed. The same-instant case, repeated 100 times, is layer 2's race test (`docs/layer2/RUBRIC.md` REG-04).

**Restart here** (after a straight run through scene 7 no restart is needed):

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S13
```

### Scene 9: someone edits history

**Who:** Vedant, in the terminal and then as `admin@harbor.example`.

1. The operator tries to edit the ledger:

   ```bash
   infra/scripts/tamper-try.sh
   ```

   Four attempts, four refusals: update and delete, as the registry's app role and its owner role.

2. An administrator forces one edit past the guards:

   ```bash
   infra/scripts/tamper-force.sh
   ```

   It prints the ledger seq it changed (seq 5 in a straight run).

3. New tab, sign in as `admin@harbor.example`, Auditor, **Verify now**.

**The room sees:** "The database refuses. On a copy with a forced edit, verify fails and points at the entry": the registry chain is BROKEN and the row with the printed seq is marked FIRST BAD ENTRY.

**Say:** the forced edit is on the demo registry itself, not on a copy, because the bank verifies the live registry (D7). The bank recomputed the whole chain and compared it with the signed checkpoints it holds; the console only shows its answer. A reset undoes the edit.

4. Undo it, sign in again (the reset ends every bank sign-in), and press Verify now: OK, "No break found."

   ```bash
   infra/scripts/reset.sh
   ```

Always run this reset before anything else: the registry stays edited until you do, and a bank that stores a failed checkpoint stops submitting until its data is reset.

**Restart here:**

```bash
infra/scripts/reset.sh && infra/scripts/replay-to.sh S15
```

### Recovery

A straight run from scene 1 to scene 9 needs no command between scenes. If anything goes wrong, run the scene's "Restart here" line, then sign in again in every bank tab. The operator tab stays signed in (two hours).

| Problem | Do |
|---|---|
| A tab is back on the sign-in page | Sign in again. The 15 minutes ran out, or the stack was reset |
| `TAPE_DUPLICATE` on upload | That file is already in. Use the link in the error, or restart the scene |
| The wrong file, facility or kind was uploaded | Restart the scene |
| `LOGIN_RATE_LIMITED` | Wait the seconds shown, or run `infra/scripts/reset.sh` and replay |
| A page or service does not answer | `infra/scripts/health.sh` names it; `infra/scripts/up.sh` restarts what is down |
| Everything is odd | `infra/scripts/down.sh --volumes`, then `infra/scripts/up.sh` |

A replay takes a minute or two. If the room cannot wait, play the backup video.

### Backup video

Recorded in phase 4 on the demo laptop, after two clean full runs from a fresh start (`docs/layer3/BUILD_PLAN_FULL.md` "Phases", gate 4).

1. Prepare: `infra/scripts/down.sh --volumes`, `infra/scripts/up.sh`, `e2e/run-scenes.sh` (it must pass; it leaves the stack at the start of scene 1).
2. Turn on Do Not Disturb. Close mail, chat, password managers and any window showing `.env` or `infra/.env.stack`. Decline the browser's offer to save a password. Use a window with no other tabs or bookmarks showing.
3. Run the clipboard commands before recording a sign-in, so no password command or value is on screen. The password field shows dots only.
4. Press Cmd+Shift+5, choose "Record Entire Screen", turn the microphone on in Options, Record.
5. Perform scenes 1 to 9 as written, narrating. Record one take per scene if that is easier.
6. Stop from the menu bar. Save as `~/Movies/onepledge-demo-<date>.mov`, outside the repository. Never commit a video.
7. Play it back once: every outcome is readable, and no password, key or secrets file appears. Copy it to a second device.
8. Clear the clipboard (`pbcopy < /dev/null`) and run `infra/scripts/reset.sh`.

### Rehearsal and release check

The release check is one ordered procedure in `docs/layer3/RUBRIC.md` (D32). It runs these scenes, a scan for raw values in the shared databases, layer 2's retry and race procedures, and the layer 1 scorecard. Nobody signs off their own layer.

Questions the room may ask are answered in `docs/THREAT_MODEL.md`.
