# OnePledge: rules for coding agents

OnePledge is built in three layers, each with its own owner, folders and rules. Follow the rules of
the layer you are working in, and only those. Do not edit another layer's folders without its owner.

| Layer | Owner | Folders | Read before working there |
|---|---|---|---|
| 1: bank side and data | Nayan | `datagen/`, `outside_records/`, `bank_agent/`, `evaluation/`, `tools/` | `docs/layer1/CONTEXT.md` |
| 2: key holders, registry, ledger verifier | Shreyas | `key_holder/`, `registry/`, `ledger_verifier/` | `docs/layer2/CONTEXT.md` |
| 3: console, stack, end to end | Vedant | `console/`, `infra/`, `e2e/`, `.github/` | `docs/layer3/CLAUDE.md` |

Rules for every layer:

- `contracts/` is shared. A change there needs all three owners.
- Never commit a secret. `.env` and `infra/.env.stack` are git-ignored and stay that way.
- No raw loan value (VIN, borrower, amount, date) in a log, an error or anything sent to the registry.
- `make ci` passes before a merge into `main`.
