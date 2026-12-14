"""Miscellaneous functions that are private to xrpl.core.keypairs."""

import hashlib
from string import hexdigits

import Crypto.Hash.RIPEMD160 as RIPEMD160
from typing_extensions import Final

from xrpl.core.keypairs.exceptions import XRPLKeypairsException

# Private keys are 32 bytes, so 64 hexadecimal characters, for both
# Ed25519 and secp256k1, once any algorithm prefix has been removed.
_PRIVATE_KEY_BODY_LENGTH: Final[int] = 64


def sha512_first_half(message: bytes) -> bytes:
    """
    Returns the first 32 bytes of SHA-512 hash of message.

    Args:
        message: Bytes input to hash.

    Returns:
        The first 32 bytes of SHA-512 hash of message.
    """
    return hashlib.sha512(message).digest()[:32]


def get_account_id(public_key: bytes) -> bytes:
    """
    Returns the account ID for a given public key. See
    https://xrpl.org/cryptographic-keys.html#account-id-and-address
    to learn about the relationship between keys and account IDs.

    Args:
        public_key: Unencoded public key.

    Returns:
        The account ID for the given public key.
    """
    sha_hash = hashlib.sha256(public_key).digest()
    return bytes(RIPEMD160.new(sha_hash).digest())


def parse_private_key_body(key_body: str, algorithm_name: str) -> int:
    """
    Validates the hexadecimal body of a private key, then parses it to an integer.

    The validation must happen before parsing. ``int(key_body, 16)`` raises a
    ``ValueError`` whose message embeds the string it failed to parse, so calling
    it on unvalidated input places private-key material into exception text that
    applications routinely write to logs or send to error reporters.

    Args:
        key_body: The private key as hexadecimal, with any algorithm prefix
            already removed.
        algorithm_name: Name of the signing algorithm, used to build the error
            message. Never contains key material.

    Returns:
        The private key as an integer.

    Raises:
        XRPLKeypairsException: If key_body is not exactly
            ``_PRIVATE_KEY_BODY_LENGTH`` hexadecimal characters. The message of
            this exception never includes key_body.
    """
    is_hex = all(char in hexdigits for char in key_body)
    if len(key_body) != _PRIVATE_KEY_BODY_LENGTH or not is_hex:
        raise XRPLKeypairsException(
            f"Invalid {algorithm_name} private key: expected "
            f"{_PRIVATE_KEY_BODY_LENGTH} hexadecimal characters. "
            "The invalid value is omitted to keep key material out of logs."
        )
    return int(key_body, 16)
