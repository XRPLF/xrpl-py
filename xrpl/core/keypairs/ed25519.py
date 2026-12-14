"""Ed25519 elliptic curve cryptography interface."""

from __future__ import annotations

from hashlib import sha512
from typing import Tuple, Type, cast

from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa
from ecpy.curves import Curve  # type: ignore
from ecpy.eddsa import EDDSA  # type: ignore
from ecpy.keys import ECPrivateKey, ECPublicKey  # type: ignore
from typing_extensions import Final, Self

from xrpl.core.keypairs.crypto_implementation import CryptoImplementation
from xrpl.core.keypairs.exceptions import XRPLKeypairsException
from xrpl.core.keypairs.helpers import parse_private_key_body, sha512_first_half

PREFIX: Final[str] = "ED"
_CURVE: Final[Curve] = Curve.get_curve("Ed25519")
_SIGNER: Final[EDDSA] = EDDSA(sha512)

# RFC 8032 group order L and base point B.
_GROUP_ORDER: Final[int] = 2**252 + 27742317777372353535851937790883648493
_BASE_POINT: Final[ECC.EccPoint] = eddsa.import_public_key(
    bytes.fromhex("58" + "66" * 31)
).pointQ


class ED25519(CryptoImplementation):
    """Methods for using the Ed25519 cryptographic system."""

    @classmethod
    def derive_keypair(
        cls: Type[Self], decoded_seed: bytes, is_validator: bool
    ) -> Tuple[str, str]:
        """
        Derives a key pair in Ed25519 format for use with the XRP Ledger from a
        seed value.

        Args:
            decoded_seed: The Ed25519 seed to derive a key pair from, as bytes.
            is_validator: Whether to derive a validator keypair.
                However, validator signing keys cannot use Ed25519.
                (See `#3434 <https://github.com/ripple/rippled/issues/3434>`_
                for more information.)

        Returns:
            A (public key, private key) pair derived from the given seed.

        Raises:
            XRPLKeypairsException: If the keypair is a validator keypair.
        """
        if is_validator:
            raise XRPLKeypairsException("Validator key pairs cannot use Ed25519")

        raw_private = sha512_first_half(decoded_seed)
        private = ECPrivateKey(int.from_bytes(raw_private, "big"), _CURVE)
        public = EDDSA.get_public_key(private, sha512)
        return (
            cls._format_key(cls._public_key_to_str(public)),
            cls._format_key(cls._private_key_to_str(private)),
        )

    @classmethod
    def sign(cls: Type[Self], message: bytes, private_key: str) -> bytes:
        """
        Signs a message using a given Ed25519 private key.

        Args:
            message: The message to sign, as bytes.
            private_key: The private key to use to sign the message.

        Returns:
            The signature of the message.

        Raises:
            XRPLKeypairsException: If private_key is not a well-formed Ed25519
                private key. The message of this exception never includes
                private_key.
        """
        # Validate before parsing: int(raw_private, 16) would otherwise quote the
        # private key back in its ValueError.
        raw_private = (
            private_key[len(PREFIX) :]
            if private_key[: len(PREFIX)].upper() == PREFIX
            else private_key
        )
        wrapped_private = ECPrivateKey(
            parse_private_key_body(raw_private, "Ed25519"), _CURVE
        )
        return cast(bytes, _SIGNER.sign(message, wrapped_private))

    @classmethod
    def is_valid_message(
        cls: Type[Self], message: bytes, signature: bytes, public_key: str
    ) -> bool:
        """
        Verifies the signature on a given message.

        Args:
            message: The message to validate.
            signature: The signature of the message.
            public_key: The public key to use to verify the message and
                signature.

        Returns:
            Whether the message is valid for the given signature and public key.
        """
        # Matches rippled (ed25519Canonical + ed25519-donna): S < L, then
        # S*B - k*A must encode to exactly R. pycryptodome's own verify checks
        # 8*S*B == 8*R + 8*k*A, which accepts signatures rippled rejects.
        raw_public = bytes.fromhex(public_key[len(PREFIX) :])
        try:
            if len(signature) != 64 or len(raw_public) != 32:
                return False
            s = int.from_bytes(signature[32:], "little")
            if s >= _GROUP_ORDER:
                return False
            neg_a = -eddsa.import_public_key(raw_public).pointQ
            k_hash = sha512(signature[:32] + raw_public + message).digest()
        except (ValueError, TypeError):
            return False
        k = int.from_bytes(k_hash, "little") % _GROUP_ORDER
        # Negate A before multiplying: pycryptodome can't copy the order-2 point,
        # which k*A can be when A has a small-order component.
        check_r = _BASE_POINT * s + neg_a * k
        return ECC.EccKey(point=check_r).export_key(format="raw") == signature[:32]

    @classmethod
    def _public_key_to_str(cls: Type[Self], key: ECPublicKey) -> str:
        return cast(str, _CURVE.encode_point(key.W).hex())

    @classmethod
    def _format_key(cls: Type[Self], keystr: str) -> str:
        if len(keystr) < 64:
            keystr = keystr.zfill(64)
        return (PREFIX + keystr).upper()
