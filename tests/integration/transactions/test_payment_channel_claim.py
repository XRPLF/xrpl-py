from hashlib import sha512

from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa

from tests.constants import ED25519_GROUP_ORDER
from tests.integration.integration_test_case import IntegrationTestCase
from tests.integration.it_utils import (
    fund_wallet_async,
    sign_and_reliable_submission_async,
    test_async_and_sync,
)
from tests.integration.reusable_values import DESTINATION, PAYMENT_CHANNEL, WALLET
from xrpl.constants import CryptoAlgorithm
from xrpl.core import keypairs
from xrpl.core.binarycodec import encode_for_signing_claim
from xrpl.models.requests import AccountChannels, ChannelVerify
from xrpl.models.transactions import PaymentChannelClaim, PaymentChannelCreate
from xrpl.wallet import Wallet

_CLAIM_AMOUNT = "100000"
_ED25519_BASE_POINT = "58" + "66" * 31
# A point of order 8 (from libsodium's small-order blocklist).
_ED25519_ORDER_8_POINT = (
    "c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac037a"
)


class TestPaymentChannelClaim(IntegrationTestCase):
    @test_async_and_sync(globals())
    async def test_receiver_claim(self, client):
        response = await sign_and_reliable_submission_async(
            PaymentChannelClaim(
                account=WALLET.address,
                channel=PAYMENT_CHANNEL.result["tx_json"]["hash"],
            ),
            WALLET,
            client,
        )
        self.assertTrue(response.is_successful())

    @test_async_and_sync(globals())
    async def test_ed25519_claim_signature(self, client):
        wallet = Wallet.create(algorithm=CryptoAlgorithm.ED25519)
        await fund_wallet_async(wallet)
        await sign_and_reliable_submission_async(
            PaymentChannelCreate(
                account=wallet.address,
                amount="1000000",
                destination=DESTINATION.address,
                settle_delay=86400,
                public_key=wallet.public_key,
            ),
            wallet,
            client,
        )
        channels = await client.request(AccountChannels(account=wallet.address))
        channel_id = channels.result["channels"][0]["channel_id"]

        payload = encode_for_signing_claim(
            {"channel": channel_id, "amount": _CLAIM_AMOUNT}
        )
        canonical = bytes.fromhex(keypairs.sign(payload, wallet.private_key))

        # Malleate: (R || S) -> (R || S + L), where L is the Ed25519 group order.
        r, s = canonical[:32], int.from_bytes(canonical[32:], "little")
        malleated = r + ((s + ED25519_GROUP_ORDER) % (2**256)).to_bytes(32, "little")
        self.assertNotEqual(canonical, malleated)

        # The malleated (wrong) signature must be rejected by both xrpl-py and
        # rippled.
        self.assertFalse(
            keypairs.is_valid_message(
                bytes.fromhex(payload), malleated, wallet.public_key
            )
        )
        malleated_verify = await client.request(
            ChannelVerify(
                channel_id=channel_id,
                amount=_CLAIM_AMOUNT,
                public_key=wallet.public_key,
                signature=malleated.hex().upper(),
            )
        )
        self.assertFalse(malleated_verify.result["signature_verified"])

        # The channel owner signs over R = r*B + T, with T of order 8. A
        # cofactored check accepts this; rippled's cofactorless check doesn't.
        a = int(
            ECC.construct(curve="Ed25519", seed=bytes.fromhex(wallet.private_key[2:])).d
        )
        base = eddsa.import_public_key(bytes.fromhex(_ED25519_BASE_POINT)).pointQ
        order_8 = eddsa.import_public_key(bytes.fromhex(_ED25519_ORDER_8_POINT)).pointQ
        nonce = 12345
        r_point = ECC.EccKey(point=base * nonce + order_8).export_key(format="raw")
        k_hash = sha512(
            r_point + bytes.fromhex(wallet.public_key[2:]) + bytes.fromhex(payload)
        )
        k = int.from_bytes(k_hash.digest(), "little") % ED25519_GROUP_ORDER
        small_order_r = r_point + ((nonce + k * a) % ED25519_GROUP_ORDER).to_bytes(
            32, "little"
        )
        self.assertFalse(
            keypairs.is_valid_message(
                bytes.fromhex(payload), small_order_r, wallet.public_key
            )
        )
        small_order_r_verify = await client.request(
            ChannelVerify(
                channel_id=channel_id,
                amount=_CLAIM_AMOUNT,
                public_key=wallet.public_key,
                signature=small_order_r.hex().upper(),
            )
        )
        self.assertFalse(small_order_r_verify.result["signature_verified"])

        # The canonical (correct) signature must be accepted by both.
        self.assertTrue(
            keypairs.is_valid_message(
                bytes.fromhex(payload), canonical, wallet.public_key
            )
        )
        canonical_verify = await client.request(
            ChannelVerify(
                channel_id=channel_id,
                amount=_CLAIM_AMOUNT,
                public_key=wallet.public_key,
                signature=canonical.hex().upper(),
            )
        )
        self.assertTrue(canonical_verify.result["signature_verified"])

    @test_async_and_sync(globals())
    async def test_secp256k1_claim_signature(self, client):
        wallet = Wallet.create(algorithm=CryptoAlgorithm.SECP256K1)
        await fund_wallet_async(wallet)
        await sign_and_reliable_submission_async(
            PaymentChannelCreate(
                account=wallet.address,
                amount="1000000",
                destination=DESTINATION.address,
                settle_delay=86400,
                public_key=wallet.public_key,
            ),
            wallet,
            client,
        )
        channels = await client.request(AccountChannels(account=wallet.address))
        channel_id = channels.result["channels"][0]["channel_id"]

        payload = encode_for_signing_claim(
            {"channel": channel_id, "amount": _CLAIM_AMOUNT}
        )
        canonical = bytes.fromhex(keypairs.sign(payload, wallet.private_key))

        # Malleate: insert a non-minimal leading 0x00 into the DER `r` integer.
        # DER: 0x30 <total_len> 0x02 <r_len> <r...> 0x02 <s_len> <s...>.
        malleated = (
            bytes([0x30, canonical[1] + 1, 0x02, canonical[3] + 1, 0x00])
            + canonical[4:]
        )
        self.assertNotEqual(canonical, malleated)

        # The malleated (wrong) signature must be rejected by both xrpl-py and
        # rippled.
        self.assertFalse(
            keypairs.is_valid_message(
                bytes.fromhex(payload), malleated, wallet.public_key
            )
        )
        malleated_verify = await client.request(
            ChannelVerify(
                channel_id=channel_id,
                amount=_CLAIM_AMOUNT,
                public_key=wallet.public_key,
                signature=malleated.hex().upper(),
            )
        )
        self.assertFalse(malleated_verify.result["signature_verified"])

        # The canonical (correct) signature must be accepted by both.
        self.assertTrue(
            keypairs.is_valid_message(
                bytes.fromhex(payload), canonical, wallet.public_key
            )
        )
        canonical_verify = await client.request(
            ChannelVerify(
                channel_id=channel_id,
                amount=_CLAIM_AMOUNT,
                public_key=wallet.public_key,
                signature=canonical.hex().upper(),
            )
        )
        self.assertTrue(canonical_verify.result["signature_verified"])
