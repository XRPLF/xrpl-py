"""Collection of public constants for XRPL."""

import re
from decimal import Context
from enum import Enum
from typing import Pattern

from typing_extensions import Final


class CryptoAlgorithm(str, Enum):
    """Represents the supported cryptography algorithms."""

    ED25519 = "ed25519"
    SECP256K1 = "secp256k1"


class XRPLException(Exception):
    """Base Exception for XRPL library."""

    pass


SPECIAL_CHARS_CURRENCY_CODE = re.escape("?!@#$%^&*(){}[]<>|")
ISO_CURRENCY_REGEX: Final[Pattern[str]] = re.compile(
    "[A-Za-z0-9" + SPECIAL_CHARS_CURRENCY_CODE + "]{3}"
)
"""
Matches ISO currencies like "USD" or "EUR" in the format allowed by XRPL.
Check the docs for more information:
https://xrpl.org/currency-formats.html#standard-currency-codes

:meta private:
"""

HEX_REGEX: Final[Pattern[str]] = re.compile(r"^[0-9A-Fa-f]+$")

HEX_CURRENCY_REGEX: Final[Pattern[str]] = re.compile("[A-F0-9]{40}")
"""
Matches hex-encoded currencies in the format allowed by XRPL.

:meta private:
"""

STANDARD_FORMAT_HEX_REGEX: Final[Pattern[str]] = re.compile("0{24}[0-9a-f]{6}0{10}")
"""
Matches the full hex representation of a standard (ISO-style) XRPL currency code:
bytes  0-11 (hex chars  0-23) must all be zero,
bytes 12-14 (hex chars 24-29) can be any hex value (the 3-char code position),
bytes 15-19 (hex chars 30-39) must all be zero.

Note: bytes.hex() returns lowercase in Python 3, so this pattern uses lowercase a-f.

Mirrors rippled's kSIsoBits mask and xrpl.js STANDARD_FORMAT_HEX_REGEX.
Testing the whole string at once prevents the class of bug where only a
subset of the reserved bytes is inspected (cf. DGE-7416).

:meta private:
"""

HEX_MPTID_REGEX: Final[Pattern[str]] = re.compile(r"^[0-9A-Fa-f]{48}$")

# Constants for validating amounts.
MIN_IOU_EXPONENT: Final[int] = -96
"""
:meta private:
"""
MAX_IOU_EXPONENT: Final[int] = 80
"""
:meta private:
"""
MAX_IOU_PRECISION: Final[int] = 16
"""
:meta private:
"""
MIN_IOU_MANTISSA: Final[int] = 10**15
"""
:meta private:
"""
MAX_IOU_MANTISSA: Final[int] = 10**16 - 1
"""
:meta private:
"""

# Configure Decimal
IOU_DECIMAL_CONTEXT: Final[Context] = Context(
    prec=MAX_IOU_PRECISION, Emax=MAX_IOU_EXPONENT, Emin=MIN_IOU_EXPONENT
)
"""
Decimal context for working with IOUs.
:meta private:
"""

DROPS_DECIMAL_CONTEXT: Final[Context] = Context(prec=18, Emin=0, Emax=18)
"""
Decimal context for working with drops.
:meta private:
"""

MAX_NFT_URI_LENGTH: Final[int] = 512
"""
The maximum length of a hex-encoded NFT URI in characters.
"""
