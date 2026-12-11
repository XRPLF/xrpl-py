from unittest import TestCase

from xrpl.core.addresscodec import decode_classic_address
from xrpl.core.binarycodec import XRPLBinaryCodecException, decode, encode
from xrpl.core.binarycodec.binary_wrappers.binary_parser import BinaryParser
from xrpl.core.binarycodec.types.path_set import PathSet

buffer = (
    "31585E1F3BD02A15D6"
    "185F8BB9B57CC60DEDDB37C10000000000000000000000004254430000000000"
    "585E1F3BD02A15D6185F8BB9B57CC60DEDDB37C131E4FE687C90257D3D2D694C"
    "8531CDEECBE84F33670000000000000000000000004254430000000000E4FE68"
    "7C90257D3D2D694C8531CDEECBE84F3367310A20B3C85F482532A9578DBB3950"
    "B85CA06594D100000000000000000000000042544300000000000A20B3C85F48"
    "2532A9578DBB3950B85CA06594D1300000000000000000000000005553440000"
    "0000000A20B3C85F482532A9578DBB3950B85CA06594D1FF31585E1F3BD02A15"
    "D6185F8BB9B57CC60DEDDB37C100000000000000000000000042544300000000"
    "00585E1F3BD02A15D6185F8BB9B57CC60DEDDB37C131E4FE687C90257D3D2D69"
    "4C8531CDEECBE84F33670000000000000000000000004254430000000000E4FE"
    "687C90257D3D2D694C8531CDEECBE84F33673115036E2D3F5437A83E5AC3CAEE"
    "34FF2C21DEB618000000000000000000000000425443000000000015036E2D3F"
    "5437A83E5AC3CAEE34FF2C21DEB6183000000000000000000000000055534400"
    "000000000A20B3C85F482532A9578DBB3950B85CA06594D1FF31585E1F3BD02A"
    "15D6185F8BB9B57CC60DEDDB37C1000000000000000000000000425443000000"
    "0000585E1F3BD02A15D6185F8BB9B57CC60DEDDB37C13157180C769B66D942EE"
    "69E6DCC940CA48D82337AD000000000000000000000000425443000000000057"
    "180C769B66D942EE69E6DCC940CA48D82337AD10000000000000000000000000"
    "00000000000000003000000000000000000000000055534400000000000A20B3"
    "C85F482532A9578DBB3950B85CA06594D100"
)

expected_json = [
    [
        {
            "account": "r9hEDb4xBGRfBCcX3E4FirDWQBAYtpxC8K",
            "currency": "BTC",
            "issuer": "r9hEDb4xBGRfBCcX3E4FirDWQBAYtpxC8K",
        },
        {
            "account": "rM1oqKtfh1zgjdAgbFmaRm3btfGBX25xVo",
            "currency": "BTC",
            "issuer": "rM1oqKtfh1zgjdAgbFmaRm3btfGBX25xVo",
        },
        {
            "account": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B",
            "currency": "BTC",
            "issuer": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B",
        },
        {
            "currency": "USD",
            "issuer": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B",
        },
    ],
    [
        {
            "account": "r9hEDb4xBGRfBCcX3E4FirDWQBAYtpxC8K",
            "currency": "BTC",
            "issuer": "r9hEDb4xBGRfBCcX3E4FirDWQBAYtpxC8K",
        },
        {
            "account": "rM1oqKtfh1zgjdAgbFmaRm3btfGBX25xVo",
            "currency": "BTC",
            "issuer": "rM1oqKtfh1zgjdAgbFmaRm3btfGBX25xVo",
        },
        {
            "account": "rpvfJ4mR6QQAeogpXEKnuyGBx8mYCSnYZi",
            "currency": "BTC",
            "issuer": "rpvfJ4mR6QQAeogpXEKnuyGBx8mYCSnYZi",
        },
        {
            "currency": "USD",
            "issuer": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B",
        },
    ],
    [
        {
            "account": "r9hEDb4xBGRfBCcX3E4FirDWQBAYtpxC8K",
            "currency": "BTC",
            "issuer": "r9hEDb4xBGRfBCcX3E4FirDWQBAYtpxC8K",
        },
        {
            "account": "r3AWbdp2jQLXLywJypdoNwVSvr81xs3uhn",
            "currency": "BTC",
            "issuer": "r3AWbdp2jQLXLywJypdoNwVSvr81xs3uhn",
        },
        {"currency": "XRP"},
        {
            "currency": "USD",
            "issuer": "rvYAfWj5gh67oV6fW32ZzP3Aw4Eubs59B",
        },
    ],
]


class TestPathSet(TestCase):
    def test_from_value(self):
        pathset = PathSet.from_value(expected_json)
        self.assertEqual(buffer, str(pathset))

    def test_from_value_to_json(self):
        pathset = PathSet.from_value(expected_json)
        self.assertEqual(pathset.to_json(), expected_json)

    def test_from_parser_to_json(self):
        parser = BinaryParser(buffer)
        pathset = PathSet.from_parser(parser)
        self.assertEqual(pathset.to_json(), expected_json)

    def test_raises_invalid_value_type(self):
        invalid_value = 1
        self.assertRaises(XRPLBinaryCodecException, PathSet.from_value, invalid_value)


class TestPathStepMpt(TestCase):
    """Encodes and decodes MPT path steps, and rejects invalid path steps."""

    ACCOUNT = "rsjFqp7jgizfFrfJRmAr7TQXY8E78TFFxr"
    HOP_ISSUER = "rPT1Sjq2YGrBMTttX4GZHjKu9dyfzbpAYe"
    # A 4-byte sequence followed by a 20-byte AccountID.
    MPT_ID = "00000001" + "AA" * 20

    def _base_tx(self, **overrides):
        tx = {
            "TransactionType": "Payment",
            "Account": self.ACCOUNT,
            "Destination": self.HOP_ISSUER,
            "Amount": {"currency": "USD", "issuer": self.HOP_ISSUER, "value": "1"},
            "Sequence": 1,
            "Fee": "12",
            "SigningPubKey": "",
            "Flags": 0,
            "Paths": [[{"account": self.HOP_ISSUER}]],
        }
        tx.update(overrides)
        return tx

    def _account_hex(self, classic_address: str) -> str:
        return decode_classic_address(classic_address).hex().upper()

    def test_round_trips_mpt_path_step(self):
        tx = self._base_tx(Paths=[[{"mpt_issuance_id": self.MPT_ID}]])
        decoded = decode(encode(tx))
        self.assertEqual(decoded["Account"], self.ACCOUNT)
        self.assertEqual(decoded["Paths"], [[{"mpt_issuance_id": self.MPT_ID}]])

    def test_round_trips_mpt_path_step_with_issuer(self):
        mpt_id = "00000001" + self._account_hex(self.HOP_ISSUER)
        step = {"mpt_issuance_id": mpt_id, "issuer": self.HOP_ISSUER}
        decoded = decode(encode(self._base_tx(Paths=[[step]])))
        self.assertEqual(decoded["Paths"], [[step]])

    def test_rejects_mpt_path_step_with_a_different_issuer(self):
        step = {"mpt_issuance_id": self.MPT_ID, "issuer": self.HOP_ISSUER}
        with self.assertRaisesRegex(
            XRPLBinaryCodecException,
            "A PathStep issuer must match the issuer in its mpt_issuance_id",
        ):
            encode(self._base_tx(Paths=[[step]]))

    def test_rejects_unrecognized_path_step_type_bit(self):
        blob = encode(self._base_tx())
        # Replace the whole account step (type byte 01 and its AccountID).
        hop = "01" + self._account_hex(self.HOP_ISSUER)
        idx = blob.find(hop)
        self.assertGreater(idx, 0)
        invalid = blob[:idx] + "80" + blob[idx + len(hop) :]
        with self.assertRaisesRegex(
            XRPLBinaryCodecException, "Invalid PathStep type byte: 0x80"
        ):
            decode(invalid)

    def test_rejects_empty_path_step_type_byte_when_decoding(self):
        hop = "01" + self._account_hex(self.HOP_ISSUER)
        parser = BinaryParser(hop + "FF00" + hop + "00")
        with self.assertRaisesRegex(
            XRPLBinaryCodecException, "Invalid PathStep type byte: 0x00"
        ):
            PathSet.from_parser(parser)

    def test_rejects_currency_and_mpt_when_encoding(self):
        step = {"currency": "USD", "mpt_issuance_id": self.MPT_ID}
        with self.assertRaisesRegex(
            XRPLBinaryCodecException,
            "A PathStep cannot contain both currency and mpt_issuance_id",
        ):
            encode(self._base_tx(Paths=[[step]]))

    def test_rejects_currency_and_mpt_when_decoding(self):
        parser = BinaryParser("50" + "00" * 44)  # 0x50 = currency + MPT bits
        with self.assertRaisesRegex(
            XRPLBinaryCodecException,
            "A PathStep cannot contain both currency and mpt_issuance_id",
        ):
            PathSet.from_parser(parser)

    def test_rejects_empty_path_step(self):
        with self.assertRaisesRegex(
            XRPLBinaryCodecException,
            "A PathStep must contain at least one of account, currency, "
            "mpt_issuance_id, or issuer",
        ):
            encode(self._base_tx(Paths=[[{"account": self.HOP_ISSUER}, {}]]))
