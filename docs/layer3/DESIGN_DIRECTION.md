# OnePledge Console: Design Direction (WP16)

Version 2, 2026-12-07. Replaces the earlier ideation document "One Pleasure Design Direction". That document described a broader, earlier concept (a blockchain ledger, a loan officer typing one VIN, confidence scores, a rule engine). This version describes OnePledge as it is actually built on `l3/build`, keeps the visual system from the research, and maps it onto the screens that exist.

Use this file as the brief for WP16. WP16 changes how the console looks. It does not add features.

---

## 1. What OnePledge is

**One line:** OnePledge is the Stripe of double-pledge prevention: quiet, precise infrastructure that lets banks lend against car loans without the same loan being pledged to two banks at once, and without any bank showing its loan book to anyone.

**How it works, as built:**

1. A lender pledges a pool of car loans to a bank. The bank's analyst uploads the **loan tape** (a file of loans) into the bank's own console.
2. The bank cleans the rows and runs **local checks** (title exists, lienholder matches, payments received, contract present). Loans that fail are **held inside the bank** and never leave it.
3. Loans that pass are turned into **scrambled codes** through two independent **key holders**. Nobody, including OnePledge, can turn a code back into a VIN.
4. The bank sends only the codes to the shared **registry**. The registry **locks** each code. If another bank already holds it, the result is a **conflict**: both banks get an **alert** about their own loan, and neither learns who the other bank is.
5. Every registry action is written to a **hash-chained ledger** (not a blockchain) with signed **checkpoints**. Each upload gets a signed **certificate**.
6. A bank can **release** loans; another bank can then lock them with no alert.
7. An **auditor** can verify the whole ledger and see exactly which entry was tampered with.

**Who uses the console:**

| Role | Login | What they do |
|---|---|---|
| Bank analyst | Bank login (Harbor, Northgate, Calder) | Upload back books and pledges, watch progress, read loans, alerts, certificates, start alert reviews |
| Bank credit officer | Bank login | Everything the analyst does, plus release loans, retry tapes, submit a position on an alert, sync the registry |
| OnePledge operator | Console-only login | Read the registry ledger and checkpoint. Sees codes only, never a VIN, name or amount |
| Auditor | Bank ADMIN login | Run verification and see where the ledger chain breaks |

**The Stripe analogy, precisely:** Stripe made payments feel like calm, trustworthy infrastructure: clear states, exact numbers, machine values you can copy, nothing decorative between the user and the answer. OnePledge should feel the same for pledges. The reference class is Stripe (including Radar), Linear, Vercel and Ramp. It is not a bank portal and not a crypto product.

---

## 2. Design principles

1. **The answer first.** Every screen leads with its status (Locked, Conflict, Held, Completed, Broken). The user reads the status and can stop there.
2. **Privacy is visible in the design.** Codes, hashes and ids are shown as short monospace values. The other bank is never named or hinted at. The operator screen never shows a VIN, a name or an amount, and the design should make that look intentional, not empty.
3. **The console shows, the bank decides.** The console displays what the bank and registry return. It never computes a verdict, a score or a count of its own.
4. **Readable on a projector.** This console will be demoed live in a room. Status, numbers and codes must be readable from the back.
5. **The one-sentence test.** Remove colour and motion from any screen. It must still be completely usable and unambiguous.

---

## 3. Visual system

**Canvas and ink**
- Light mode only. Warm off-white canvas (Ramp's `#f4f2f0` is the measured reference) or pure white, with white surfaces for cards and tables.
- Near-black ink for text. Vercel's light palette (no saturated colour outside status) is the palette reference.

**Type**
- **Inter** for all interface text (the most-used typeface across SiteInspire's curated index).
- **A monospace font** (Geist Mono is the Vercel reference) for machine values: codes, hashes, ids, seq numbers, VINs on bank screens, timestamps.
- Mono values are **click-to-copy**, with a short "Copied" confirmation.
- Hierarchy comes from size and spacing, with very few weights (Ramp's restraint). Numbers use tabular figures and are right-aligned in tables.

**Lines, shapes, depth**
- 1px hairline borders, flat surfaces, **no shadows**.
- Small radii: about 6px for buttons and pills, 8 to 10px for inputs, 12px for cards.
- Space does the grouping, not boxes. Hairlines are reserved for tables and the edges of cards.

**Colour has exactly one job: status**

| Meaning | Colour | Used for |
|---|---|---|
| Good, done | Green | LOCKED (for the bank that holds it), COMPLETED, chain OK, check PASS |
| Problem | Red | CONFLICT, FAILED, chain BROKEN, check FAIL |
| Needs attention | Amber | HELD_LOCAL, REVIEWING, LIKELY match, in progress |
| Neutral | Grey | PENDING, RELEASED, UNKNOWN, NEW |

- Status is always **icon + word + colour**, never colour alone.
- Nothing else in the interface is saturated. If a screen seems to need a second accent colour, the screen is wrong.
- All text and pills meet WCAG AA contrast. The axe checks in e2e must keep passing.

**The status pill**
- One component, used identically in tables, detail headers and the auditor screen, so its meaning is learned once.
- Soft tinted background (about 15% tint), dark text of the same hue, icon, rounded.
- **Status pill is not the same component as a metadata tag.** A tag (bank code, tape kind, match basis, token kind) is neutral grey and never uses status colour.

**Motion**
- At most one considered motion per surface, 150 to 250 ms, never bouncy.
- Motion only informs: a tape stage completing on the progress line, a "Copied" confirmation, a row appearing.
- Respect `prefers-reduced-motion`.

---

## 4. Patterns mapped to the real screens

### 4.1 Layout and navigation
- Left sidebar with the role's screens (from `roles.ts`), a quiet header with the bank name, role and email, and Sign out.
- The operator and auditor screens use the same shell and tokens. No separate "admin" look.

### 4.2 Tapes: upload and progress (scene 1)
- Upload form: facility and kind must both be chosen (already enforced).
- **Progress as a connected stage line** (ThreeUI's four-step journey): Received, Clean, Check, Scramble, Lock, Completed, with each stage marked from the bank's own stage history. The current stage carries the one motion on this screen.
- Counts as a uniform grid of numbers (rows, rejected, fixed, held, locked, conflict), with the most important number largest.
- Certificates listed below, each with a signed-and-verified status pill.

### 4.3 Tape items and certificates (scene 2)
- Dense, readable tables: sticky muted header, right-aligned numbers, status column as a pill.
- Certificate detail as a fixed record: status, ids and hashes in mono with copy, counts, signing details. Same order on every certificate.

### 4.4 Alerts (scenes 3 and 4)
- List: status pill, match kind, basis tag, loan reference, received time. Newest first.
- Detail page in three parts:
  1. **Status banner**: the alert status and match kind (EXACT or LIKELY).
  2. **"How it matched" panel**, the console's version of Stripe Radar's "why this verdict": match basis, fields that agreed, fields that did not agree, and the bank's own explanation text with its source labelled. No score, and no rule text written by the console.
  3. **Properties rail** (Linear) on the right: loan reference, facility, received, status, position. Identical on every alert.
- Review actions (Start review, Submit position) follow the role rules exactly as they are now.
- Never name, colour-code or otherwise hint at the other bank.

### 4.5 Loans, held list and lineage (scenes 5 and 7)
- Loans table with state and facility filters, and counts where the bank provides them.
- The held list (HELD_LOCAL) reads as "stopped inside the bank": amber pill, and the failed checks visible.
- **Lineage as a timeline**: tape, cleaning, the four local checks with PASS/FAIL/UNKNOWN pills, registry request (or "none"), codes held (count only). Evidence shown as tidy key-value pairs, not raw JSON, where possible.
- Release (credit officer only): selection and the release panel stay as they are; make the action clearly deliberate with a confirm step.

### 4.6 Race (scene 8)
- Per-row outcomes: each raced loan shows LOCKED or CONFLICT as a pill. The two bank tabs should look identical apart from the bank name.

### 4.7 Operator: registry ledger (scene 6)
- Latest checkpoint as a compact card: seq, head hash (mono, copy), signed time.
- Ledger table: seq, event type tag, time, hashes in mono. The narrow-window squeeze of the hash columns must be fixed: truncate hashes in the middle with copy, and let the table scroll horizontally.
- Search box over the fetched events with a clear result line ("0 of 4616 events").
- A small, calm note that this view shows codes only, by design.

### 4.8 Auditor: verify (scene 9)
- One primary action: **Verify**.
- Result as a large status banner: chain OK (green) or BROKEN (red) with the failure reason.
- The ledger headers around the break, with the bad row clearly marked (red left border, pill, seq in mono), in the style of an inspectable log (Vercel build logs).

### 4.9 States
- Every list keeps its loading, empty and error states. Empty states use one plain sentence. Error states show the code, message and request id in mono.

---

## 5. Out of scope for WP16 (future work)

These came from the earlier ideation. They need new endpoints, new data or business logic in the console, so they are **not built**. They can appear on a "future work" slide.

- A 0 to 100 confidence score (the registry returns EXACT/LIKELY and a basis; a score would be invented)
- A rule engine (Allow, Block, Review, Challenge) and rule performance views
- Changes to the review workflow, severity pickers, hold-to-confirm
- Cmd+K lookup and J/K keyboard triage
- Executive dashboard, number tickers, ROI calculator, live activity feed, weekly digests
- Connections graph per VIN, investigation boards, named fraud-pattern library, case cards
- Public or dealer VIN lookup
- Marketing site, globe, gradients, 3D or shader visuals of any kind

---

## 6. What to avoid

- **Crypto styling:** no gradients, glow, purple or blue neon, glassmorphism, particles, token icons. Do not call the ledger a blockchain anywhere.
- **Legacy bank portal:** no navy and grey, no heavy shadows, no mega-menus, no all-caps headers with icons.
- **Dark mode:** the console is light. Linear's structure is welcome, its dark palette is not.
- **Decoration near status:** nothing animated or coloured near a status pill except the pill itself.
- **Hinting at the other bank:** no names, colours, icons or counts that reveal which bank holds a conflicting loan.

---

## 7. References (verified links)

Use these only for specific details. The research behind this brief is already done.

**Anchors**
- Stripe Radar, risk outcomes and the "why" pattern: https://docs.stripe.com/radar/transaction-risk-prevention
- Linear features (properties rail, mono ids, activity timeline): https://linear.app/features
- Linear issue status docs (status ladder): https://linear.app/docs/issue-property#issue-status
- Vercel deployments docs (status table, one-word status pills): https://vercel.com/docs/deployments
- Vercel build logs docs (inspectable log for the auditor screen): https://examples.vercel.com/docs/deployments/logs
- Ramp duplicate flagging at intake: https://ramp.com/blog/accounts-payable/duplicate-invoices
- Ramp audit log and roles: https://ramp.com/blog/governance-that-runs-itself

**Components and conventions**
- Component Gallery, Badge (status pill vs tag): https://component.gallery/components/badge/
- Component Gallery, Table: https://component.gallery/components/table/
- Component Gallery, Alert: https://component.gallery/components/alert/
- Component Gallery, Modal (release confirm): https://component.gallery/components/modal/
- 21st.dev data table (row patterns): https://21st.dev/@aadixc0de/components/data-table
- ThreeUI four-step "how it works" (stage line structure only, not its dark skin): https://threeui.com/landing-pages/aniwall.html
- SiteInspire fonts index (Inter): https://www.siteinspire.com/fonts/all

**Visual tone (structure only, light palette)**
- Are.na explore, the classic white app: https://www.are.na/explore
- Minimal.gallery finance examples: https://www.slash.com/ , https://pipe.com/ , https://acctual.com
- It's Nice That style breakdown (one accent, spent once): https://stylr.dev/styles/itsnicethat

**Not to use:** Shadergradient, Originkit globe, Hover States, Awwwards spectacle winners, any gallery's crypto or web3 section.

---

## 8. Rules for the WP16 build

- Theme tokens and shared components only. Do not change data hooks, API calls, `roles.ts`, routes or logic.
- Keep every test id and accessible role the e2e tests use.
- Keep every loading, empty and error state.
- WCAG AA contrast; axe must still pass.
- After applying the direction, run `e2e/run-scenes.sh`; every test must still pass.
