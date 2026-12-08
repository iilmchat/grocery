"""Shared identifier helpers for Grocery contracts.

The GTIN/GS1 check lives here so that every consumer uses exactly one
implementation.  Values are always handled as strings: leading zeros are
significant and an identifier must never be converted to ``int``.

Scope
-----
* :func:`is_valid_gtin` validates length, characters and the GS1 Mod-10
  check digit for GTIN-8/12/13/14 (EAN-8, UPC-A, EAN-13, GTIN-14).
* :func:`compute_gtin_check_digit` is the shared primitive used by
  validators, fixture builders and collectors.
* The module does **not** merge products.  A value that is not a valid GTIN
  remains an unverified candidate and may only stay in evidence/payload.
"""

from __future__ import annotations

import re
from typing import Final

GTIN_LENGTHS: Final[frozenset[int]] = frozenset({8, 12, 13, 14})

# Format names used by ``common.schema.json`` and retailer payloads.
GTIN_FORMAT_LENGTHS: Final[dict[str, int]] = {
    "GTIN-8": 8,
    "EAN-8": 8,
    "GTIN-12": 12,
    "UPC-A": 12,
    "GTIN-13": 13,
    "EAN-13": 13,
    "GTIN-14": 14,
}

_DIGITS_RE = re.compile(r"^[0-9]+$")


def compute_gtin_check_digit(body: str) -> int:
    """Return the GS1 Mod-10 check digit for ``body`` (all digits but the check).

    The calculation is performed on the string representation so that leading
    zeros are preserved and never lost through integer conversion.
    """

    if not isinstance(body, str) or not body or not _DIGITS_RE.fullmatch(body):
        raise ValueError("GTIN body must be a non-empty string of digits")
    total = 0
    # Weight 3 applies to the rightmost body digit, then alternates.
    for index, char in enumerate(reversed(body)):
        total += int(char) * (3 if index % 2 == 0 else 1)
    return (10 - total % 10) % 10


def is_valid_gtin(value: object, *, allowed_lengths: frozenset[int] | set[int] = GTIN_LENGTHS) -> bool:
    """Return ``True`` when ``value`` is a syntactically valid GTIN string.

    ``value`` must already be a string.  Integers are rejected deliberately:
    converting ``0001234567890`` to ``1234567890`` would destroy leading zeros.
    """

    if not isinstance(value, str):
        return False
    if len(value) not in allowed_lengths:
        return False
    if not _DIGITS_RE.fullmatch(value):
        return False
    try:
        expected = compute_gtin_check_digit(value[:-1])
    except ValueError:
        return False
    return expected == int(value[-1])


def expected_length_for_format(fmt: str) -> int | None:
    """Return the digit length for a known GTIN format name, else ``None``."""

    return GTIN_FORMAT_LENGTHS.get(fmt)
