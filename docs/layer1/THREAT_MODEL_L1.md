# OnePledge layer 1: threat model

The threats of `docs/BUILD_PLAN.md` section 7 that touch layer 1, each with the control layer 1
implements, the file that implements it, and the test or `docs/layer1/RUBRIC.md` id that proves
it. Paths of the bank agent are relative to `bank_agent/src/onepledge_bank_agent/` and its tests
to `bank_agent/tests/`. The key holders and the registry here are test doubles
(`contracts/fakes/`); the controls that belong to them in production are layer 2's and are listed
only where the bank agent's own behaviour depends on them.

## Threats and controls

| Threat (BUILD_PLAN 7) | Layer 1 control | Implemented in | Proved by |
|---|---|---|---|
| Registry database stolen | The bank sends the registry codes only: the eight tokens of each loan, its loan reference and key version, never a VIN, a name, an amount or a date. | `application/request_planning.py`, `infrastructure/http/registry_wire.py` | `integration/test_log_canary.py::test_no_canary_value_reaches_any_log_record_or_any_service_on_the_registry_side`; `integration/test_three_banks.py` (E2E-05); SEC-10 |
| Operator of a shared service is curious | Each token input is hashed to a point and blinded with a fresh random scalar before it leaves the bank; each key holder sees only blinded points and holds one of two keys; the bank unblinds and keeps the result. | `infrastructure/crypto/blinder.py` (`OprfBlinder`), `application/tokenize_loans.py`, `domain/tokenization.py` | `unit/test_tokenization.py` (every step of the vector, two holders equal direct evaluation); `contract/test_vectors.py`; BANK-04, SEC-10 |
| One key holder compromised | A code needs both holders' keys in sequence; one key alone gives the bank nothing it can compare. A holder's refusal, rate limit or outage fails or delays the tape, it never yields a partial code. | `application/tokenize_loans.py`, `infrastructure/http/key_holder_client.py` | `integration/test_reliability.py::test_key_holder_2_failing_after_key_holder_1_answered_stores_no_token_until_resumed`; BANK-04, REL-05 |
| A bank tests guesses through fake loans | No loan is tokenised before its four local checks against outside records pass; a held loan never leaves the bank. The doubles enforce a daily cap per member and the bank treats `429 RATE_LIMITED` as a delay, not as an answer. | `domain/checks.py` (`LocalCheckRules`, `holds_locally`), `application/run_local_checks.py`; `contracts/fakes/src/onepledge_contract_fakes/daily_cap.py` | `unit/test_run_local_checks.py::test_every_accepted_loan_gets_four_results_and_a_failure_holds_it`; `contracts/fakes/tests/test_key_holder_double.py::test_daily_element_cap_refuses_the_whole_request_with_retry_after`; `unit/test_registry_clients.py`; BANK-03, E2E-05 |
| Invented or forged loans | Title, payment and contract checks inside the bank, each with its evidence stored; a loan whose title is missing or names another lienholder, with no payment in the window, or whose contract does not agree is HELD_LOCAL. | `domain/checks.py`, `application/run_local_checks.py`, `infrastructure/http/outside_records.py` | `unit/test_checks.py`; `unit/test_run_local_checks.py`; the scorecard's fraud rows (`onepledge-eval scorecard`); BANK-03, E2E-02 |
| History edited | Insert-only triggers on ten history tables and state machine guards for loans, tapes and alerts, for the app role and the owner alike; every change writes an entry into a SHA-256 hash chain in the same transaction; stage digests, re-derivation and audit replay in deep verification; registry checkpoints are signed and verified, and a broken registry history halts submissions. | `bank_agent/migrations/versions/0002_guards.py`, `0005_state_guards.py`, `0010_column_guards.py`, `0014_no_delete.py`; `domain/audit.py`, `infrastructure/audit.py`; `application/run_deep_verification.py`, `application/deep_evidence.py`; `application/verify_checkpoint.py`, `domain/checkpoint_rules.py` | `integration/test_database_guards.py`; `integration/test_integrity.py::test_an_edited_audit_entry_and_an_edited_raw_row_are_found_and_located`; `integration/test_deep_tampers.py`; `integration/test_proofs.py::test_the_halt_rule_stops_submissions_until_an_audited_operator_turns_it_off`; demo scene 9; SEC-01, SEC-12, AUD-02, AUD-03 |
| A tampered certificate | Each certificate's Ed25519 signature is verified against `REGISTRY_PUBLIC_KEYS` and its content against the stored request; a failed one is stored as evidence, fails the tape and halts the bank. | `application/verify_certificate.py`, `domain/certificate_rules.py`, `infrastructure/crypto/signatures.py` | `integration/test_proofs.py::test_a_tampered_certificate_fails_the_tape_halts_the_bank_and_a_retry_after_restore_recovers`; SEC-11 |
| Stolen service key | One key per bank and service; the services store only its SHA-256 and check it on every request; outside records keys are per client with an `active` flag. Keys come only from the environment. | `outside_records/src/onepledge_outside_records/infrastructure/db/repositories.py` (`active_client`); `contracts/fakes/src/onepledge_contract_fakes/members.py`; `evaluation/src/onepledge_evaluation/runtime/environments.py` | `outside_records/tests/test_http.py::test_a_missing_or_unknown_key_gets_401`; `evaluation/tests/test_runtime_config.py::test_the_doubles_get_each_banks_member_id_and_key_hash_never_the_key`; SEC-13 |
| Bank insider | Three roles (ANALYST, CREDIT_OFFICER, ADMIN) and one permission matrix on every endpoint, ADMIN cannot read loan data; Argon2id password hashes; HS256 tokens of 900 seconds bound to one bank and revoked by `token_version` on any role, password or active change; login rate limited with one answer for every wrong sign in; logins, denied access, lineage and audit reads and every change are audited. | `domain/access_policy.py`, `application/authorisation.py`; `infrastructure/security/password_hasher.py`, `infrastructure/security/token_issuer.py`; `application/login.py`, `domain/login_policy.py`; `application/audit_entries.py` | `integration/test_api_permission_matrix.py`; `integration/test_api_tokens.py`; `integration/test_api_login.py`; `integration/test_login_concurrency.py`; SEC-03, SEC-04, SEC-05, SEC-06, AUD-01 |

## Rules and their controls

| Rule (BUILD_PLAN 7) | Control | Implemented in | Proved by |
|---|---|---|---|
| No raw loan value in any log, error message or URL | A redacting JSON logger, with request paths kept out of its records; API errors carry codes and fixed sentences and never echo input. The VIN in outside records URLs is the one exception (SPEC 23.11, listed below). | `infrastructure/logging.py`, `interface/http/errors.py`, `interface/http/middleware.py` | `integration/test_log_canary.py`; `integration/test_api_canary.py`; the privacy section of the scorecard (`evaluation/src/onepledge_evaluation/scorecard/privacy.py`); SEC-08, SEC-09, AUD-06 |
| Least privilege database users | Services connect as the app role with exactly the grants of `GRANT_MATRIX`; the owner role migrates; a serving process refuses to start on a role with more, and the harness never gives a serving process the owner or superuser URL. | `infrastructure/db/role_check.py`, `infrastructure/db/role_guard.py`, `bank_agent/migrations/versions/0003_grants.py`, `0009_grant_matrix.py`, `0015_function_privileges.py`; `evaluation/src/onepledge_evaluation/runtime/environments.py` | `integration/test_least_privilege.py`; `integration/test_database_guards.py`; `evaluation/tests/test_runtime_config.py::test_serving_processes_get_no_owner_or_superuser_url`; SEC-02 |
| Secrets only in env files never committed | `.env` is gitignored and written with mode 0600 by `onepledge-eval env init`; `.env.example` holds `CHANGE_ME` for every secret; settings mask secrets in every representation. | `.env.example`, `evaluation/src/onepledge_evaluation/runtime/env_file.py`, `runtime/secrets.py`; `infrastructure/settings.py` | `evaluation/tests/test_runtime_config.py`; `unit/test_settings.py::test_secrets_never_appear_in_the_repr`; SEC-13 |
| Validate every input at the service edge | Uploads are checked whole (size, encoding, CSV shape, header) before anything is stored; request bodies and queries are validated against the contract's limits; answers from dependencies are bounded. | `domain/tape_file.py`, `interface/http/uploads.py`, `interface/http/bodies.py`, `infrastructure/bounded_json.py` | `integration/test_api_uploads.py`; `contract/test_bank_agent_contract.py`; `unit/test_bounded_answers.py`; SEC-07, PRES-04 |
| Passwords with a slow hash; short sessions | Argon2id; tokens live 900 seconds with no refresh. | `infrastructure/security/password_hasher.py`, `infrastructure/security/token_issuer.py` | `integration/test_api_login.py`; `integration/test_api_tokens.py::test_a_token_carries_the_claims_of_spec_16_2_and_lives_900_seconds`; SEC-03, SEC-04 |
| All data invented | Every data set comes from `onepledge-datagen` with a seed. | `datagen/` | DATA-01, DATA-02 |
| No TLS in the demo | Stated as limitation 10 below. | none | none |

## Security relevant limitations

From SPEC 23, in its words:

- Test doubles, not layer 2. The key holders and registry used here are in-memory doubles. Their state is lost on restart, they have no database, and their matching rules are a draft for Shreyas to accept or change. (SPEC 23.1)
- The OPRF is not verifiable. A holder that returns wrong (but valid) points would make the bank compute wrong codes without noticing. The `oprf` library is small and unaudited. A production system needs a verifiable OPRF with proofs. (SPEC 23.7)
- Key rotation is not implemented. A change of key version fails the affected tape with `KEY_VERSION_MISMATCH`; moving existing locks to a new key is a cross layer protocol that does not exist yet. (SPEC 23.8)
- Tokens are HS256 JWTs with a per bank shared secret, 15 minutes, no refresh and no revocation list beyond `token_version`. There is no multi factor login and no single sign-on. (SPEC 23.9)
- No TLS between services in the demo. A real deployment needs TLS everywhere and mutual authentication between the bank agent and the shared services. (SPEC 23.10)
- The VIN travels in the URL of outside records lookups (the agreed contract paths). Layer 1 keeps paths out of its own logs but cannot control intermediaries. (SPEC 23.11)
- Reads of loan lists are not audited one by one; logins, denied access, lineage and audit log reads, and every change are. (SPEC 23.12)
- The audit chain detects edits and deletions inside the log. It does not detect a truncation of the newest entries unless an older copy of the head hash is held elsewhere. Nothing exports the head hash off the host yet. (SPEC 23.13)
- Outside records are a static snapshot per run and are trusted as ground truth. In reality a contract vault is fed by the lender (which the planted cases exploit on purpose) and title offices lag. (SPEC 23.17)
- The title pending window: a loan originated within 30 days of the tape date with no title record yet is accepted if its contract checks out, so an invented loan inside that window with a fabricated contract is locked and not re-checked when the window closes. (SPEC 23.2)
- Outside records has no command to turn a client key off; the `active` flag of `api_clients` is checked on every request, but layer 1 only ever sets it.

### What deep verification cannot detect (SPEC_DECISIONS 107)

This is the one authoritative copy of the list (SPEC_DECISIONS 129):

1. A superuser who rewrites data and then rewrites the audit chain from that point on, the integrity runs, and every later entry consistently. Nothing inside one database detects that. An off-host copy of the head hash would.
2. `users.password_hash`, `users.display_name`, `users.email`: a superuser can replace them undetected. Only role and active are replayed.
3. `login_attempts` and the outbox ledger tables are operational records, not evidence, and are not reconciled.
4. A local check's evidence proves what the outside source answered at the time. Deep verification detects a later edit of the stored result; it does not ask the source again.

### Findings cannot be accepted (SPEC_DECISIONS 94)

Failed checkpoints, quarantined messages and evidence problems are never removed, so the sections that report them stay BROKEN and (for checkpoints) the halt rule stays active until an operator turns it off. There is no workflow in layer 1 for an authorised person to record that a finding was investigated and accepted. That is deliberate for now (evidence is never edited) and is a known limitation.
