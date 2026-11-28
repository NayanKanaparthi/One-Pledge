"""Integers read from text: the one place the harness turns text into an integer.

SPEC_DECISIONS 37 and 45: a well formed integer is `^-?[0-9]{1,18}$` in ASCII digits; anything else
(a `+`, a space, a point, an exponent, a non-ASCII digit, an empty value, more than 18 digits) is
INVALID_INTEGER, and a well formed integer outside its bounds is OUT_OF_RANGE. The value is built
by arithmetic over the ten ASCII digits, so no other character can count as one.
"""

from __future__ import annotations

from enum import StrEnum

MAX_DIGITS = 18
MAX_INTEGER = 10**MAX_DIGITS - 1
ASCII_DIGITS = "0123456789"


class IntegerIssue(StrEnum):
    """Why a text is not an acceptable integer."""

    INVALID_INTEGER = "INVALID_INTEGER"
    OUT_OF_RANGE = "OUT_OF_RANGE"


def is_ascii_digits(text: str) -> bool:
    """At least one character, every one of them `0` to `9`."""
    return bool(text) and all(char in ASCII_DIGITS for char in text)


def parse_integer_text(text: str, minimum: int, maximum: int) -> int | IntegerIssue:
    """The integer the text writes, or the issue that refuses it."""
    negative = text.startswith("-")
    digits = text[1:] if negative else text
    if len(digits) > MAX_DIGITS or not is_ascii_digits(digits):
        return IntegerIssue.INVALID_INTEGER
    number = 0
    for char in digits:
        number = number * 10 + ASCII_DIGITS.index(char)
    number = -number if negative else number
    if not minimum <= number <= maximum:
        return IntegerIssue.OUT_OF_RANGE
    return number
