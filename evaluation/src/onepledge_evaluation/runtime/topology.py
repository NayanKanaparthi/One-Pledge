"""The fixed shape of the layer 1 stack: three banks, outside records, two key holder doubles and the
registry double, their process names and port offsets (SPEC 3.2, 20.2)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BankSite:
    """One bank of the stack: its code, display name and port offset."""

    code: str
    name: str
    port_offset: int

    @property
    def service(self) -> str:
        """The launcher process name, for example `bank-harbor`."""
        return f"bank-{self.code.lower()}"

    @property
    def database_suffix(self) -> str:
        """The part of the database name after the prefix, for example `bank_harbor`."""
        return f"bank_{self.code.lower()}"


BANKS = (
    BankSite("HARBOR", "Harbor Bank", 101),
    BankSite("NORTHGATE", "Northgate Bank", 102),
    BankSite("CALDER", "Calder Credit Fund", 103),
)
OUTSIDE_RECORDS = "outside-records"
KEY_HOLDER_1 = "keyholder-1-fake"
KEY_HOLDER_2 = "keyholder-2-fake"
REGISTRY = "registry-fake"
OUTSIDE_PORT_OFFSET = 200
KEY_HOLDER_PORT_OFFSETS = {KEY_HOLDER_1: 301, KEY_HOLDER_2: 302}
REGISTRY_PORT_OFFSET = 400
# Start order: the doubles and outside records before the banks that call them.
SERVICE_ORDER = (REGISTRY, KEY_HOLDER_1, KEY_HOLDER_2, OUTSIDE_RECORDS, *(bank.service for bank in BANKS))
OUTSIDE_DATABASE_SUFFIX = "outside"
KEY_HOLDER_KEY_VERSION = 1


def bank_by_code(code: str) -> BankSite:
    """The bank with this code; a code outside the stack is a programming error."""
    for bank in BANKS:
        if bank.code == code:
            return bank
    raise KeyError(code)
