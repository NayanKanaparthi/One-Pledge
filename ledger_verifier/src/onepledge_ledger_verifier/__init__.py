"""OnePledge ledger verifier (SPEC section 8).

`onepledge-ledger-verifier verify` recomputes the registry's hash chain, checkpoint signatures and
certificates from the stored rows, without importing the registry and without trusting the registry
process: the hashes are recomputed here and the public keys come from the auditor's configuration.
"""
