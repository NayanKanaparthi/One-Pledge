# OnePledge architecture (all three layers)

Version 1.1, 2026-12-04. Hand off for Vedant (layer 3) and a single map of what Nayan (layer 1) and Shreyas (layer 2) already shipped on `main`.

Binding sources: `docs/BUILD_PLAN.md`, `contracts/*.yaml`. Layer specs: `docs/layer1/`, `docs/layer2/`.

| Layer | Owner | Status on `main` |
|---|---|---|
| 1 Bank side and data | Nayan Kanaparthi | Built and tested |
| 2 Shared service | Shreyas Vyamajala | Built and tested (WP1–WP9) |
| 3 Screens and delivery | Vedant Chawardol | Not started (`console/`, `infra/`, `e2e/` missing) |

---

## 1. Full system

```mermaid
flowchart TB
  subgraph L3["Layer 3 · Vedant · TO BUILD"]
    CONSOLE["console/ · Next.js<br/>analyst · officer · operator · auditor"]
    INFRA["infra/ · Compose · CI · seed/reset"]
    E2E["e2e/ · Playwright · nine scenes"]
  end

  subgraph L1["Layer 1 · Nayan · BUILT"]
    DG["datagen/"]
    OR["outside_records/"]
    BA["bank_agent/ ×3 banks"]
    EV["evaluation/"]
    FAKES["contracts/fakes/<br/>test doubles"]
    BDB[("Bank DBs<br/>raw loans")]
    ORDB[("Outside records DB")]
  end

  subgraph L2["Layer 2 · Shreyas · BUILT"]
    KH1["key_holder/ kh1 :8301"]
    KH2["key_holder/ kh2 :8302"]
    REG["registry/ :8400"]
    VER["ledger_verifier/"]
    KHDB1[("KH1 DB")]
    KHDB2[("KH2 DB")]
    RDB[("Registry DB<br/>codes + ledger")]
  end

  C[["contracts/*.yaml"]]

  CONSOLE -->|"Contract A"| BA
  CONSOLE -->|"Contract A reads"| REG
  INFRA --> L1
  INFRA --> L2
  E2E --> CONSOLE

  DG --> OR
  DG --> BA
  OR --> ORDB
  BA --> BDB
  BA -->|"VIN lookup"| OR
  BA -->|"blinded points"| KH1
  KH1 --> KH2
  BA -->|"hex codes"| REG
  KH1 --> KHDB1
  KH2 --> KHDB2
  REG --> RDB
  VER --> RDB
  EV --> BA
  FAKES -.->|"tests / make demo"| BA

  BA -.-> C
  REG -.-> C
  KH1 -.-> C
  CONSOLE -.-> C
```

### Privacy rule (every layer)

| Hop | On the wire | Raw VIN / amount visible? |
|---|---|---|
| Lender tape → bank | Raw file | Yes, only inside that bank DB |
| Bank → outside records | VIN for title / payment / contract | Yes, as a normal bank lookup |
| Bank → key holder | Blinded points only | No |
| Bank → registry | 64-hex codes only | No |
| Console → bank | That bank's UI | Yes for that bank's users only |
| Console → registry | Codes, hashes, member ids | No |

---

## 2. Layer 1 · Nayan (built)

Folders: `datagen/`, `outside_records/`, `bank_agent/`, `evaluation/`, plus doubles in `contracts/fakes/`. Spec: `docs/layer1/SPEC.md`.

### 2.1 What each package does

| Package | Role |
|---|---|
| `datagen/` | Deterministic synthetic data: three banks, two lenders, tapes, titles, payments, contracts, planted fraud, answer key |
| `outside_records/` | HTTP stand-in for title offices, payment deposits, contract vault |
| `bank_agent/` | Program inside one bank: pipeline + Contract A HTTP API |
| `evaluation/` | `.env` init, local stack, tape replay, scorecard, `make demo` narrative |
| `contracts/fakes/` | In-memory key holder and registry so layer 1 can run without layer 2 |

### 2.2 Bank agent pipeline

```mermaid
flowchart LR
  A[RECEIVED<br/>ingest tape] --> B[CLEANED]
  B --> C[CHECKED<br/>title · lien · payments · contract]
  C --> D[TOKENIZED<br/>blind → KH1 → KH2 → unblind]
  D --> E[SUBMITTED<br/>codes to registry]
  E --> F[COMPLETED<br/>certificate + outbox]
```

Loan states the UI will show: `PENDING` → `HELD_LOCAL` (failed local check) or `LOCKED` / `CONFLICT` from the registry, then `RELEASED`.

Local checks that can stop a loan before anything leaves the bank (scene 5): title exists, lienholder matches, payments received, contract present.

### 2.3 Three bank processes

| Bank | Default port | Demo emails |
|---|---|---|
| Harbor | 8101 | `analyst@harbor.example`, `officer@harbor.example`, `admin@harbor.example` |
| Northgate | 8102 | same pattern `@northgate.example` |
| Calder | 8103 | same pattern `@calder.example` |

Password: `DEMO_USER_PASSWORD` in `.env`. Each bank has its own PostgreSQL database. Raw loans never cross banks.

### 2.4 Bank database (one per bank)

Holds lenders, facilities, tape submissions, `loans_raw` (immutable), cleaned loans, local checks, `loan_tokens` (private map code → own loan), registry requests, certificates, alerts, checkpoints seen, users, insert-only audit log.

### 2.5 Contract A surface (console → bank)

Already implemented in `contracts/bank_agent.yaml`:

- Auth: `POST /v1/auth/login`, `GET /v1/auth/me`
- Facilities, tapes (upload, get, items, retry), releases
- Loans (list, search, detail, lineage, resubmit)
- Alerts (list, detail, review)
- Certificates, integrity report / verify, registry sync
- Audit log, users (admin)

### 2.6 How layer 1 talks to layer 2

The bank does not embed layer 2. It uses env URLs:

- `KEY_HOLDER_1_URL` / `KEY_HOLDER_1_API_KEY`
- `KEY_HOLDER_2_URL` / `KEY_HOLDER_2_API_KEY`
- `REGISTRY_URL` / `REGISTRY_API_KEY` / `REGISTRY_MEMBER_ID`
- `REGISTRY_PUBLIC_KEYS`

`make up` / `make demo` still point at `contracts/fakes/` doubles. Real layer 2 join: `registry/scripts/join_bank.sh`.

### 2.7 Layer 1 docs

`docs/layer1/CONTEXT.md`, `SPEC.md`, `WORK_PACKAGES.md`, `RUBRIC.md`, `SPEC_DECISIONS.md`.

---

## 3. Layer 2 · Shreyas (built)

Folders: `key_holder/`, `registry/`, `ledger_verifier/`. Spec: `docs/layer2/SPEC.md`. Work packages WP1–WP9 are merged on `main`.

### 3.1 What each package does

| Package | Port / CLI | Role |
|---|---|---|
| `key_holder/` | 8301 (kh1), 8302 (kh2) | Blind OPRF: multiply blinded points by this holder's secret scalar |
| `registry/` | 8400 | Lock / conflict / release; hash-chained ledger; certificates; checkpoints; outbox; cases |
| `ledger_verifier/` | `onepledge-ledger-verifier verify` | Recompute hashes and signatures; does not trust the registry process |

### 3.2 Layer 2 internal architecture

```mermaid
flowchart TB
  subgraph KH["key_holder/ · WP1–WP3"]
    EV["EvaluateBlinded<br/>POST /v1/evaluate"]
    AUTH1["member API key SHA-256"]
    CAP["daily element cap"]
    LOG["evaluation_log<br/>no element bytes"]
  end

  subgraph REG["registry/ · WP4–WP7"]
    GEN["RecordGenesis<br/>MEMBER_JOINED + checkpoint 1"]
    SUB["SubmitBatch / ReleaseLocks<br/>POST /v1/submissions"]
    RULES["Rules A · B · C"]
    LEDGER[("ledger_events<br/>insert-only")]
    PROJ[("locks · cases · submissions")]
    CERT["IssueCertificate · SignCheckpoint"]
    OUT["DeliverOutbox<br/>ALERT · CASE_UPDATE · CHECKPOINT"]
    READS["GET submissions · cases · ledger<br/>certificates · checkpoints · outbox"]
  end

  subgraph VER["ledger_verifier/ · WP8"]
    V["verify · name first broken seq"]
  end

  JOIN["WP9 · join_bank.sh<br/>env URLs only · bank unchanged"]

  EV --> AUTH1
  EV --> CAP
  EV --> LOG
  GEN --> LEDGER
  SUB --> RULES
  RULES --> LEDGER
  RULES --> PROJ
  RULES --> CERT
  RULES --> OUT
  READS --> PROJ
  READS --> LEDGER
  V --> LEDGER
  JOIN -.-> KH
  JOIN -.-> REG
```

### 3.3 Key holders

- One package, two processes, two databases, two secret scalars (env, never a table).
- `POST /v1/evaluate`: request elements → response same length/order. Bank blinds and unblinds; holders never see VINs.
- Auth: `X-API-Key` hashed. Cap: 429 + `Retry-After`. Bad point: whole request 422 `INVALID_ELEMENT`.
- Tokens match `contracts/examples/vectors/tokenization.json` when scalars match the vector.

### 3.4 Registry decision rules (one DB transaction)

| Rule | When | Result |
|---|---|---|
| A | This member already holds the asset token | `LOCKED`, `already_held` |
| B | Another member holds that asset token | `CONFLICT`, basis `ASSET` (`EXACT` or `LIKELY`) |
| C | Asset free but borrower + amount/date fields agree | `CONFLICT`, basis `FIELDS`, `LIKELY` |
| else | Free asset | `LOCKED` |
| Release | Caller holds lock | `RELEASED`; open cases → `CLEARED_LATE_RELEASE` |

Idempotency: header `Idempotency-Key` (64 hex). Same key + same body → stored response. Same key + different body → 409.

Privacy: another member's resource is **404**, not 403. Alerts carry only the caller's own asset token.

### 3.5 Registry HTTP (console uses a subset)

Bank / worker: `POST /v1/submissions`, outbox get/ack, certificates, checkpoints, case resolution.

Operator / auditor (Contract A): `GET /v1/cases`, `GET /v1/ledger/events` (`view=full` needs auditor key), `GET /v1/checkpoints/latest`.

### 3.6 Work packages delivered

| WP | Delivered |
|---|---|
| 1 | Package shells + health |
| 2 | Real evaluate on both holders |
| 3 | Token vector proof vs bank math |
| 4 | Registry schema, insert-only ledger, genesis |
| 5 | Submissions + rules A/B/C + release |
| 6 | Certificates, checkpoints, outbox |
| 7 | Reads, auditor ledger, 404/405 |
| 8 | Ledger verifier |
| 9 | Join bank via env / `join_bank.sh` |

### 3.7 Layer 2 docs

`docs/layer2/CONTEXT.md`, `SPEC.md`, `WORK_PACKAGES.md`, `RUBRIC.md`, `SPEC_DECISIONS.md`, `BUILD_INSTRUCTIONS.md`.

---

## 4. End-to-end sequence (L1 + L2 under the future console)

```mermaid
sequenceDiagram
  participant UI as Console L3
  participant Bank as bank_agent L1
  participant OR as outside_records L1
  participant KH1 as key_holder 1 L2
  participant KH2 as key_holder 2 L2
  participant Reg as registry L2
  participant Ver as ledger_verifier L2

  UI->>Bank: POST /v1/auth/login
  UI->>Bank: POST /v1/tapes file
  Bank->>Bank: clean rows
  Bank->>OR: title / payments / contract
  alt local check fails
    Bank-->>UI: loan HELD_LOCAL
  else checks pass
    Bank->>KH1: POST /v1/evaluate blinded
    Bank->>KH2: POST /v1/evaluate from KH1
    Bank->>Bank: unblind → hex tokens
    Bank->>Reg: POST /v1/submissions
    Reg-->>Bank: LOCKED or CONFLICT + certificate
    Bank->>Reg: GET outbox / ack
    UI->>Bank: GET /v1/loans · alerts · certificates
  end
  UI->>Reg: GET ledger / cases / checkpoint
  Ver->>Reg: verify chain offline
```

---

## 5. Layer 3 · Vedant (to build)

Folders to add: `console/`, `infra/`, `e2e/`. You call Contract A only. You do not change match rules, OPRF, or ledger logic.

### 5.1 What you deliver

| Folder | Deliverable |
|---|---|
| `console/` | Next.js + TypeScript. Feature folders. Typed client from OpenAPI |
| `infra/` | Compose starting L1 + L2 + console. GitHub Actions. Seed/reset |
| `e2e/` | Playwright for the nine scenes |

### 5.2 Console shape

Feature areas: `auth/`, `tapes/`, `loans/`, `alerts/`, `certificates/`, `integrity/`, `ledger/`, `cases/`.

Roles:

| Role | Talks to | Sees |
|---|---|---|
| Bank analyst / officer | That bank's agent (8101–8103) | That bank's loans, alerts, certificates |
| Operator | Registry (+ maybe bank admin APIs) | Codes only |
| Auditor | Registry `view=full` + verifier result | Where the chain breaks |

Screens show data and collect clicks. No business rules in components (~150 lines). Generate the client from `contracts/bank_agent.yaml` and the registry paths you call.

### 5.3 Nine scenes → screens

| Scene | Layer 1+2 already do | Your UI must show |
|---|---|---|
| 1 Joining | Pipeline + certificate | Upload back book, progress, certificate |
| 2 Honest pledge | Lock + certificate | Clean pledge result |
| 3 Double pledge | CONFLICT + two alerts | Alerts on both banks; no other bank named |
| 4 Disguised copy | LIKELY + kinds_matched | Likely match detail |
| 5 Invented loan | HELD_LOCAL, nothing sent | Held list |
| 6 Operator view | Registry codes only | Search/ledger without raw values |
| 7 Release | RELEASED then other bank LOCKED | Release then re-lock with no alert |
| 8 Race | One lock under concurrency | Race control + outcome |
| 9 Tamper | Verifier fails at seq | Auditor verify screen |

### 5.4 Suggested order

1. Scaffold `console/`, `infra/`, `e2e/` + Compose for existing L1/L2.
2. Auth, facilities, tapes (scenes 1–2).
3. Loans, alerts, certificates (scenes 3–5).
4. Operator + auditor registry views (scenes 6, 9).
5. Release + race (scenes 7–8).
6. Playwright, seed/reset, CI, demo script.

---

## 6. Ports and env (defaults)

| Service | Port |
|---|---|
| Bank Harbor / Northgate / Calder | 8101 / 8102 / 8103 |
| Key holder 1 / 2 | 8301 / 8302 |
| Registry | 8400 |
| Console (you choose) | e.g. 3000 |

Compose must set the bank → layer 2 URL variables listed in section 2.6. Details: `registry/README.md`, `key_holder/README.md`, root `README.md`.

---

## 7. Repository map

```
onepledge/
  contracts/           shared OpenAPI + fakes          (all three)
  datagen/             L1 data                         (Nayan)
  outside_records/     L1 lookups                      (Nayan)
  bank_agent/          L1 bank program                 (Nayan)
  evaluation/          L1 demo + scorecard             (Nayan)
  key_holder/          L2 OPRF holders                 (Shreyas)
  registry/            L2 registry + join script       (Shreyas)
  ledger_verifier/     L2 chain check                  (Shreyas)
  console/             L3 Next.js                      (Vedant · missing)
  infra/               L3 Compose + CI                 (Vedant · missing)
  e2e/                 L3 Playwright                   (Vedant · missing)
  docs/
    BUILD_PLAN.md
    layer1/            L1 SPEC / rubric
    layer2/            L2 SPEC / rubric
    layer3/            this architecture handoff
```

---

## 8. Boundaries

| Layer | Owns | Never does |
|---|---|---|
| 1 | Raw loans, local checks, bank API, scorecard | Registry DB writes; real key holders |
| 2 | Scramble, locks, ledger, certificates, verifier | Raw loan values; screens |
| 3 | UI, Compose, CI, e2e, demo script | Match rules, OPRF math, lock uniqueness |

`contracts/` and the release checklist need all three approvals. Branches: `l1/...`, `l2/...`, `l3/...`. Nobody merges their own PR.

---

## 9. Read order for Vedant

1. This file  
2. `docs/BUILD_PLAN.md`  
3. `contracts/bank_agent.yaml` and `contracts/registry.yaml`  
4. Root `README.md` (how L1 and L2 run; join script)  
5. `docs/layer1/CONTEXT.md` and `docs/layer2/CONTEXT.md`  
6. `registry/README.md` (pointing the bank at layer 2)

---

## Detailed layer 2 view

```mermaid
flowchart TB
  subgraph L3["Layer 3 · Vedant · TO BUILD"]
    CONSOLE["console/ · Next.js<br/>analyst · officer · operator · auditor"]
    INFRA["infra/ · Compose · CI · seed/reset"]
    E2E["e2e/ · Playwright · nine scenes"]
  end

  subgraph L1["Layer 1 · Nayan · on main"]
    BA["bank_agent<br/>TokenizeLoans · SubmitPledge · SyncOutbox"]
    BDB[("Bank DB")]
  end

  subgraph L2["Layer 2 · Shreyas · WP1–WP9 merged on main"]
    subgraph KH["key_holder/ · WP1–WP3"]
      KH1["kh1 :8301<br/>EvaluateBlinded<br/>POST /v1/evaluate · GET /healthz"]
      KH2["kh2 :8302<br/>EvaluateBlinded<br/>POST /v1/evaluate · GET /healthz"]
      KHDB1[("KH1 DB<br/>key_versions · evaluation_log<br/>rate_limits · credentials")]
      KHDB2[("KH2 DB")]
      VEC["WP3 · tokenization.json<br/>8 kinds match"]
    end

    subgraph REG["registry/ · WP4–WP7"]
      GEN["WP4 · RecordGenesis<br/>MEMBER_JOINED + checkpoint 1"]
      LEDGER[("ledger_events<br/>insert-only hash chain")]
      SUB["WP5 · SubmitBatch / ReleaseLocks<br/>POST /v1/submissions<br/>Rules A · B · C"]
      LOCKS[("pledge_locks · cases · submissions")]
      CERT["WP6 · IssueCertificate · SignCheckpoint<br/>DeliverOutbox"]
      ROUTES["WP6/7 HTTP<br/>GET certificates · checkpoints<br/>GET/POST outbox<br/>GET submissions · cases<br/>POST cases/resolution<br/>GET ledger/events<br/>auditor view=full"]
      JOIN["WP9 · scripts/join_bank.sh<br/>env URLs only"]
    end

    subgraph VER["ledger_verifier/ · WP8"]
      VERIFY["onepledge-ledger-verifier verify<br/>recompute hashes · name broken seq"]
    end
  end

  CONSOLE -->|"Contract A · login tapes loans alerts"| BA
  CONSOLE -->|"Contract A · ledger cases checkpoints"| ROUTES
  INFRA -->|"starts L1 + L2 + console"| BA
  INFRA -->|"starts holders + registry"| SUB
  E2E -->|"Playwright nine scenes"| CONSOLE

  BA --> BDB
  BA -->|"1 blinded points"| KH1
  KH1 -->|"2 same elements"| KH2
  KH2 -->|"3 points"| BA
  BA -.-> VEC
  BA -->|"4 codes + Idempotency-Key"| SUB
  SUB --> LOCKS
  SUB --> LEDGER
  GEN --> LEDGER
  SUB --> CERT
  CERT --> ROUTES
  ROUTES -->|"5 cert + alerts"| BA
  VERIFY --> LEDGER
  KH1 --> KHDB1
  KH2 --> KHDB2
  JOIN -.-> BA
```
