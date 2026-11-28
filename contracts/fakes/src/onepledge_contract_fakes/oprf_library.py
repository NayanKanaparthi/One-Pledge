"""The only module of the TEST DOUBLES package that imports `oprf`.

Every module of the package that needs the library takes it from here, so the copy of libsodium
that `rbcl` writes when `oprf` is first imported is removed in every process that loads it
(`library_copy.py`, SPEC_DECISIONS 152).
"""

from __future__ import annotations

import oprf

from onepledge_contract_fakes.library_copy import remove_rbcl_copy

__all__ = ["oprf"]

remove_rbcl_copy()
