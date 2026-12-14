from hashlib import sha512
from unittest import TestCase
from unittest.mock import patch

from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa

from tests.constants import ED25519_GROUP_ORDER, SECP256K1_GROUP_ORDER
from xrpl.constants import CryptoAlgorithm
from xrpl.core import keypairs
from xrpl.core.addresscodec.exceptions import XRPLAddressCodecException
from xrpl.core.keypairs.exceptions import XRPLKeypairsException

_ED25519_BASE_POINT = "58" + "66" * 31
# A point of order 8 (from libsodium's small-order blocklist).
_ED25519_ORDER_8_POINT = (
    "c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac037a"
)
_ED25519_IDENTITY = "01" + "00" * 31

_DUMMY_HEX = "0102030405060708090a0b0c0d0e0f10"
_DUMMY_HEX_TOO_SHORT = "0102030405060708090a0b0c0d0e"
_DUMMY_HEX_TOO_LONG = "0102030405060708090a0b0c0d0e0f101112"


class TestMain(TestCase):
    # unfortunately, this patching is very brittle; it depends on the syntax
    # used to import secrets within the calling module.
    @patch(
        "xrpl.core.keypairs.main.token_bytes",
        autospec=True,
        return_value=bytes.fromhex(_DUMMY_HEX),
    )
    def test_generate_seed_no_params(self, _randbytes):
        output = keypairs.generate_seed()
        self.assertEqual(output, "sEdSKaCy2JT7JaM7v95H9SxkhP9wS2r")

    def test_generate_seed_entropy_provided(self):
        output = keypairs.generate_seed(_DUMMY_HEX)
        self.assertEqual(output, "sEdSKaCy2JT7JaM7v95H9SxkhP9wS2r")

    def test_generate_seed_ed25519(self):
        output = keypairs.generate_seed(_DUMMY_HEX, CryptoAlgorithm.ED25519)
        self.assertEqual(output, "sEdSKaCy2JT7JaM7v95H9SxkhP9wS2r")

    def test_generate_seed_secp256k1(self):
        output = keypairs.generate_seed(_DUMMY_HEX, CryptoAlgorithm.SECP256K1)
        self.assertEqual(output, "sp5fghtJtpUorTwvof1NpDXAzNwf5")

    def test_generate_seed_entropy_provided_too_short(self):
        with self.assertRaises(XRPLAddressCodecException):
            keypairs.generate_seed(_DUMMY_HEX_TOO_SHORT)

    def test_generate_seed_entropy_provided_too_long(self):
        with self.assertRaises(XRPLAddressCodecException):
            keypairs.generate_seed(_DUMMY_HEX_TOO_LONG)

    def test_derive_keypair_ed25519(self):
        public, private = keypairs.derive_keypair("sEdSKaCy2JT7JaM7v95H9SxkhP9wS2r")
        self.assertEqual(
            public,
            "ED01FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63",
        )
        self.assertEqual(
            private,
            "EDB4C4E046826BD26190D09715FC31F4E6A728204EADD112905B08B14B7F15C4F3",
        )

    def test_derive_keypair_ed25519_validator(self):
        with self.assertRaises(XRPLKeypairsException):
            keypairs.derive_keypair("sEdSKaCy2JT7JaM7v95H9SxkhP9wS2r", validator=True)

    def test_derive_keypair_ed25519_different_prefix(self):
        public, private = keypairs.derive_keypair(
            "ssB9S5Mca2hGZ73xNs4gruS1GY7fB", algorithm=CryptoAlgorithm.ED25519
        )
        self.assertEqual(
            public,
            "ED6BBFC23A490D021B87D25563C15DA953A7F0F1A493DAA3767FB27F82E2F80C3D",
        )
        self.assertEqual(
            private,
            "ED644E705250E4D736875E85DD3E5FBABA4E12E004549202010228E17D3D574576",
        )

    def test_derive_keypair_secp256k1(self):
        public, private = keypairs.derive_keypair("sp5fghtJtpUorTwvof1NpDXAzNwf5")
        self.assertEqual(
            public,
            "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435",
        )
        self.assertEqual(
            private,
            "00D78B9735C3F26501C7337B8A5727FD53A6EFDBC6AA55984F098488561F985E23",
        )

    def test_derive_keypair_secp256k1_validator(self):
        public, private = keypairs.derive_keypair(
            "sp5fghtJtpUorTwvof1NpDXAzNwf5",
            validator=True,
        )
        self.assertEqual(
            public,
            "03B462771E99AAE9C7912AF47D6120C0B0DA972A4043A17F26320A52056DA46EA8",
        )
        self.assertEqual(
            private,
            "001A6B48BF0DE7C7E425B61E0444E3921182B6529867685257CEDC3E7EF13F0F18",
        )

    def test_derive_classic_address_ed25519(self):
        self.assertEqual(
            keypairs.derive_classic_address(
                "ED01FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63",
            ),
            "rLUEXYuLiQptky37CqLcm9USQpPiz5rkpD",
        )

    def test_derive_classic_address_secp256k1(self):
        self.assertEqual(
            keypairs.derive_classic_address(
                "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435",
            ),
            "rU6K7V3Po4snVhBBaU29sesqs2qTQJWDw1",
        )

    def test_sign_ed25519(self):
        signature = keypairs.sign(
            b"test message",
            "EDB4C4E046826BD26190D09715FC31F4E6A728204EADD112905B08B14B7F15C4F3",
        )
        self.assertEqual(
            signature,
            (
                "CB199E1BFD4E3DAA105E4832EEDFA36413E1F44205E"
                "4EFB9E27E826044C21E3E2E848BBC8195E8959BADF8"
                "87599B7310AD1B7047EF11B682E0D068F73749750E"
            ),
        )

    def test_sign_secp256k1(self):
        signature = keypairs.sign(
            b"test message",
            "00D78B9735C3F26501C7337B8A5727FD53A6EFDBC6AA55984F098488561F985E23",
        )
        self.assertEqual(
            signature,
            (
                "30440220583A91C95E54E6A651C47BEC22744E0B101"
                "E2C4060E7B08F6341657DAD9BC3EE02207D1489C739"
                "5DB0188D3A56A977ECBA54B36FA9371B40319655B1B4429E33EF2D"
            ),
        )

    def test_is_valid_message_ed25519(self):
        output = keypairs.is_valid_message(
            b"test message",
            bytes.fromhex(
                (
                    "CB199E1BFD4E3DAA105E4832EEDFA36413E1F442"
                    "05E4EFB9E27E826044C21E3E2E848BBC8195E895"
                    "9BADF887599B7310AD1B7047EF11B682E0D068F73749750E"
                ),
            ),
            "ED01FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63",
        )
        self.assertTrue(output)

    def test_is_valid_message_secp256k1(self):
        output = keypairs.is_valid_message(
            b"test message",
            bytes.fromhex(
                (
                    "30440220583A91C95E54E6A651C47BEC22744E0B101E2C"
                    "4060E7B08F6341657DAD9BC3EE02207D1489C7395DB018"
                    "8D3A56A977ECBA54B36FA9371B40319655B1B4429E33EF2D"
                ),
            ),
            "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435",
        )
        self.assertTrue(output)

    def test_is_valid_message_ed25519_bad_key(self):
        output = keypairs.is_valid_message(
            b"test message",
            bytes.fromhex(
                (
                    "CB199E1BFD4E3DAA105E4832EEDFA36413E1F442"
                    "05E4EFB9E27E826044C21E3E2E848BBC8195E895"
                    "9BADF887599B7310AD1B7047EF11B682E0D068F73749750E"
                ),
            ),
            "ED11FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63",
        )
        self.assertFalse(output)

    def test_is_valid_message_secp256k1_bad_key(self):
        output = keypairs.is_valid_message(
            b"test message",
            bytes.fromhex(
                (
                    "30440220583A91C95E54E6A651C47BEC22744E0B101E2C"
                    "4060E7B08F6341657DAD9BC3EE02207D1489C7395DB018"
                    "8D3A56A977ECBA54B36FA9371B40319655B1B4429E33EF2D"
                ),
            ),
            "031D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435",
        )
        self.assertFalse(output)

    def test_is_valid_message_ed25519_bad_sig(self):
        output = keypairs.is_valid_message(
            b"test message",
            bytes.fromhex(
                (
                    "CB199E1BFD4E3DAA105E4832EEDFA36413E1F442"
                    "05E4EFB9E27E826044C21E3E2E848BBC8195E895"
                    "9BADF887599B7310AD1B7047EF11B682E0D068F73749750F"
                ),
            ),
            "ED01FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63",
        )
        self.assertFalse(output)

    def test_is_valid_message_secp256k1_bad_sig(self):
        output = keypairs.is_valid_message(
            b"test message",
            bytes.fromhex(
                (
                    "30440220583A91C95E54E6A651C47BEC22744E0B101E2C"
                    "4060E7B08F6341657DAD9BC3EE02207D1489C7395DB018"
                    "8D3A56A977ECBA54B36FA9371B40319655B1B4429E33EF2F"
                ),
            ),
            "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435",
        )
        self.assertFalse(output)

    def test_is_valid_message_ed25519_rejects_non_canonical_s(self):
        message = b"test message"
        private_key = (
            "EDB4C4E046826BD26190D09715FC31F4E6A728204EADD112905B08B14B7F15C4F3"
        )
        public_key = (
            "ED01FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63"
        )
        signature = bytes.fromhex(keypairs.sign(message, private_key))
        # The canonical signature must still verify.
        self.assertTrue(keypairs.is_valid_message(message, signature, public_key))

        # Malleate: (R || S) -> (R || S + L), leaving R unchanged.
        r, s = signature[:32], int.from_bytes(signature[32:], "little")
        malleated = r + ((s + ED25519_GROUP_ORDER) % (2**256)).to_bytes(32, "little")
        self.assertNotEqual(signature, malleated)
        self.assertFalse(keypairs.is_valid_message(message, malleated, public_key))

    def test_is_valid_message_ed25519_rejects_small_order_component_in_r(self):
        message = b"test message"
        private_key = (
            "EDB4C4E046826BD26190D09715FC31F4E6A728204EADD112905B08B14B7F15C4F3"
        )
        public_key = (
            "ED01FA53FA5A7E77798F882ECE20B1ABC00BB358A9E55A202D0D0676BD0CE37A63"
        )
        a = int(ECC.construct(curve="Ed25519", seed=bytes.fromhex(private_key[2:])).d)
        base = eddsa.import_public_key(bytes.fromhex(_ED25519_BASE_POINT)).pointQ
        order_8 = eddsa.import_public_key(bytes.fromhex(_ED25519_ORDER_8_POINT)).pointQ

        # Sign with nonce r, but publish r_point as R.
        def sign_over(r, r_point):
            r_bytes = ECC.EccKey(point=r_point).export_key(format="raw")
            k_hash = sha512(r_bytes + bytes.fromhex(public_key[2:]) + message)
            k = int.from_bytes(k_hash.digest(), "little") % ED25519_GROUP_ORDER
            s = (r + k * a) % ED25519_GROUP_ORDER
            return r_bytes + s.to_bytes(32, "little")

        r = 12345
        # A signature over R = r*B is valid.
        self.assertTrue(
            keypairs.is_valid_message(message, sign_over(r, base * r), public_key)
        )
        # Signing the same way over R = r*B + T, with T of order 8, passes a
        # cofactored check (8*T vanishes) but not rippled's cofactorless one.
        self.assertFalse(
            keypairs.is_valid_message(
                message, sign_over(r, base * r + order_8), public_key
            )
        )

    def test_is_valid_message_ed25519_rejects_s_equal_to_group_order(self):
        message = b"test message"
        # With the identity as public key, (R, S) = (identity, 0) is valid for
        # any message (rippled agrees), so S = L can only fail on S < L.
        public_key = "ED" + _ED25519_IDENTITY.upper()
        identity = bytes.fromhex(_ED25519_IDENTITY)
        zero_s = identity + (0).to_bytes(32, "little")
        s_is_l = identity + ED25519_GROUP_ORDER.to_bytes(32, "little")
        self.assertTrue(keypairs.is_valid_message(message, zero_s, public_key))
        self.assertFalse(keypairs.is_valid_message(message, s_is_l, public_key))

    def test_is_valid_message_secp256k1_rejects_non_canonical_der(self):
        message = b"test message"
        private_key = (
            "00D78B9735C3F26501C7337B8A5727FD53A6EFDBC6AA55984F098488561F985E23"
        )
        public_key = (
            "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435"
        )
        signature = bytes.fromhex(keypairs.sign(message, private_key))
        # The canonical signature must still verify.
        self.assertTrue(keypairs.is_valid_message(message, signature, public_key))

        # DER layout: 0x30 <total_len> 0x02 <r_len> <r...> 0x02 <s_len> <s...>.
        # Insert an extra 0x00 in front of r, bumping the sequence and r length
        # bytes by one; everything from r onward is carried over verbatim.
        non_canonical = (
            bytes([0x30, signature[1] + 1, 0x02, signature[3] + 1, 0x00])
            + signature[4:]
        )
        self.assertNotEqual(signature, non_canonical)
        self.assertFalse(keypairs.is_valid_message(message, non_canonical, public_key))

    def test_is_valid_message_secp256k1_rejects_high_s(self):
        message = b"test message"
        private_key = (
            "00D78B9735C3F26501C7337B8A5727FD53A6EFDBC6AA55984F098488561F985E23"
        )
        public_key = (
            "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435"
        )
        signature = bytes.fromhex(keypairs.sign(message, private_key))
        self.assertTrue(keypairs.is_valid_message(message, signature, public_key))

        # (r, s) and (r, n - s) are both valid ECDSA signatures; rippled accepts
        # only the low-S one.
        r_len = signature[3]
        r = signature[4 : 4 + r_len]
        s = int.from_bytes(signature[6 + r_len :], "big")
        high_s = (SECP256K1_GROUP_ORDER - s).to_bytes(32, "big").lstrip(b"\x00")
        if high_s[0] & 0x80:
            high_s = b"\x00" + high_s
        body = bytes([0x02, r_len]) + r + bytes([0x02, len(high_s)]) + high_s
        malleated = bytes([0x30, len(body)]) + body
        self.assertNotEqual(signature, malleated)
        self.assertFalse(keypairs.is_valid_message(message, malleated, public_key))

    def test_is_valid_message_secp256k1_rejects_negative_integer(self):
        # This message's r has its top bit set, so DER pads it with a leading
        # 0x00. Dropping the pad leaves the same bytes, now read as negative.
        message = b"test message 0"
        private_key = (
            "00D78B9735C3F26501C7337B8A5727FD53A6EFDBC6AA55984F098488561F985E23"
        )
        public_key = (
            "030D58EB48B4420B1F7B9DF55087E0E29FEF0E8468F9A6825B01CA2C361042D435"
        )
        signature = bytes.fromhex(keypairs.sign(message, private_key))
        self.assertEqual(signature[4], 0x00)
        self.assertTrue(signature[5] & 0x80)
        self.assertTrue(keypairs.is_valid_message(message, signature, public_key))

        malleated = (
            bytes([0x30, signature[1] - 1, 0x02, signature[3] - 1]) + signature[5:]
        )
        self.assertFalse(keypairs.is_valid_message(message, malleated, public_key))

    def test_is_valid_message_ed25519_rejects_small_order_public_key(self):
        # With a public key of order 8, (R, S) = (identity, 0) passed ECPy's check
        # for about a third of messages, all rejected by rippled. rippled (and this
        # verifier) accept it only when k is a multiple of 8; here k % 8 == 6.
        message = b"test message 2"
        public_key = "ED" + _ED25519_ORDER_8_POINT.upper()
        signature = bytes.fromhex(_ED25519_IDENTITY) + (0).to_bytes(32, "little")
        self.assertFalse(keypairs.is_valid_message(message, signature, public_key))


class TestPrivateKeyDisclosure(TestCase):
    """
    Signing must reject malformed private keys without quoting them.

    int(key, 16) raises a ValueError that embeds the string it failed to parse,
    so an unvalidated parse would put key material into exception text that
    applications routinely write to logs.
    """

    # A malformed key whose body is a distinctive, greppable marker.
    _SECRET_MARKER = "deadbeefcafe"
    _MALFORMED_ED = "ED" + _SECRET_MARKER.ljust(64, "z")
    _MALFORMED_SECP = _SECRET_MARKER.ljust(64, "z")

    def _assert_no_disclosure(self, context, secret):
        message = str(context.exception)
        self.assertNotIn(secret, message)
        self.assertNotIn(secret.upper(), message)

    def test_sign_ed25519_malformed_key_raises_without_disclosure(self):
        with self.assertRaises(XRPLKeypairsException) as context:
            keypairs.sign(b"test message", self._MALFORMED_ED)
        self._assert_no_disclosure(context, self._SECRET_MARKER)

    def test_sign_secp256k1_malformed_key_raises_without_disclosure(self):
        with self.assertRaises(XRPLKeypairsException) as context:
            keypairs.sign(b"test message", self._MALFORMED_SECP)
        self._assert_no_disclosure(context, self._SECRET_MARKER)

    def test_sign_ed25519_wrong_length_key_raises_without_disclosure(self):
        with self.assertRaises(XRPLKeypairsException) as context:
            keypairs.sign(b"test message", "ED" + self._SECRET_MARKER)
        self._assert_no_disclosure(context, self._SECRET_MARKER)

    def test_sign_secp256k1_wrong_length_key_raises_without_disclosure(self):
        with self.assertRaises(XRPLKeypairsException) as context:
            keypairs.sign(b"test message", self._SECRET_MARKER)
        self._assert_no_disclosure(context, self._SECRET_MARKER)

    def test_sign_secp256k1_zero_key_rejected(self):
        with self.assertRaises(XRPLKeypairsException):
            keypairs.sign(b"test message", "0" * 64)

    def test_sign_secp256k1_key_at_group_order_rejected(self):
        group_order = "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141"
        with self.assertRaises(XRPLKeypairsException):
            keypairs.sign(b"test message", group_order)

    def test_sign_round_trip_still_works_for_both_algorithms(self):
        seeds = (
            "sEdSKaCy2JT7JaM7v95H9SxkhP9wS2r",
            "sp5fghtJtpUorTwvof1NpDXAzNwf5",
        )
        for seed in seeds:
            public, private = keypairs.derive_keypair(seed)
            signature = keypairs.sign(_DUMMY_HEX, private)
            self.assertTrue(
                keypairs.is_valid_message(
                    bytes.fromhex(_DUMMY_HEX), bytes.fromhex(signature), public
                )
            )

    def test_sign_accepts_unpadded_secp256k1_key(self):
        _, private = keypairs.derive_keypair("sp5fghtJtpUorTwvof1NpDXAzNwf5")
        self.assertEqual(len(private), 66)
        self.assertTrue(private.startswith("00"))
        self.assertEqual(
            keypairs.sign(_DUMMY_HEX, private),
            keypairs.sign(_DUMMY_HEX, private[2:]),
        )
