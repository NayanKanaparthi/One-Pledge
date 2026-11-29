"""The only module of the key holder that imports `oprf` (layer 2 SPEC_DECISIONS 25).

Every module that needs the library, the tests included, takes it from here, so the copy of
libsodium that `rbcl` writes when `oprf` is first imported is removed in every process that loads
it (`library_copy.py`, layer 1 SPEC_DECISIONS 152).
"""

from __future__ import annotations

import oprf

from onepledge_key_holder.infrastructure.library_copy import remove_rbcl_copy

__all__ = ["oprf"]

remove_rbcl_copy()
