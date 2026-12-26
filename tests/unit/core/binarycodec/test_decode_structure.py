from unittest import TestCase

from xrpl.core.binarycodec.binary_wrappers.binary_parser import BinaryParser
from xrpl.core.binarycodec.exceptions import XRPLBinaryCodecException
from xrpl.core.binarycodec.main import decode, encode
from xrpl.core.binarycodec.types.st_array import STArray
from xrpl.core.binarycodec.types.st_object import STObject
from xrpl.models.transactions.transaction import Transaction

TX_JSON = {
    "Account": "r9LqNeG6qHxjeUocjvVki2XR35weJ9mZgQ",
    "Destination": "rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh",
    "Flags": (1 << 31),
    "Sequence": 1,
    "TransactionType": "Payment",
}

# Flags (22 80000000) and Sequence (24 00000001) as encode() writes them
FLAGS_SEQUENCE = "22800000002400000001"
# A Memos array holding one Memo with MemoData AABB
MEMOS = "F9EA7D02AABBE1F1"

TOP_LEVEL_END = "Encountered an object end marker at the top level of an object."
ARRAY_END_IN_OBJECT = "Encountered an array end marker inside an object."
OBJECT_END_IN_ARRAY = "Encountered an object end marker inside an array."
NOT_AN_OBJECT = "Array contains a field that is not an object: DestinationTag"
MISSING_ARRAY_END = "Missing end-of-array marker."
MISSING_OBJECT_END = "Missing end-of-object marker."


class TestDecodeStructure(TestCase):
    def setUp(self):
        self.blob = encode(TX_JSON)

    def assert_decode_raises(self, blob, message):
        with self.assertRaises(XRPLBinaryCodecException) as error:
            decode(blob)
        self.assertEqual(str(error.exception), message)

    def test_decodes_a_valid_blob(self):
        self.assertEqual(decode(self.blob), TX_JSON)
        self.assertEqual(
            decode(self.blob + MEMOS),
            {**TX_JSON, "Memos": [{"Memo": {"MemoData": "AABB"}}]},
        )

    def test_decodes_fields_that_are_not_in_canonical_order(self):
        reordered = self.blob.replace(FLAGS_SEQUENCE, "24000000012280000000")
        self.assertNotEqual(reordered, self.blob)
        self.assertEqual(decode(reordered), TX_JSON)

    def test_raises_on_an_object_end_marker_at_the_top_level(self):
        self.assert_decode_raises(self.blob + "E1", TOP_LEVEL_END)
        self.assert_decode_raises(self.blob + "E1" + MEMOS, TOP_LEVEL_END)

    def test_raises_on_a_duplicate_field_at_the_top_level(self):
        self.assert_decode_raises(
            self.blob + "2400000002", "Duplicate field detected: Sequence"
        )

    def test_raises_on_a_duplicate_field_in_a_nested_object(self):
        self.assert_decode_raises(
            self.blob + "F9EA7D02AABB7D02CCDDE1F1",
            "Duplicate field detected: MemoData",
        )

    def test_raises_on_an_array_end_marker_inside_an_object(self):
        self.assert_decode_raises(self.blob + "F1", ARRAY_END_IN_OBJECT)
        self.assert_decode_raises(self.blob + "F9EA7D02AABBF1E1F1", ARRAY_END_IN_OBJECT)

    def test_raises_on_an_object_end_marker_inside_an_array(self):
        self.assert_decode_raises(self.blob + "F9E1F1", OBJECT_END_IN_ARRAY)

    def test_raises_on_an_array_element_that_is_not_an_object(self):
        self.assert_decode_raises(self.blob + "F92E0000002AF1", NOT_AN_OBJECT)

    def test_raises_on_an_array_that_ends_before_its_end_marker(self):
        self.assert_decode_raises(self.blob + "F9EA7D02AABBE1", MISSING_ARRAY_END)
        self.assert_decode_raises(self.blob + "F9", MISSING_ARRAY_END)

    def test_raises_on_a_nested_object_that_ends_before_its_end_marker(self):
        self.assert_decode_raises(self.blob + "EA7D02AABB", MISSING_OBJECT_END)
        self.assert_decode_raises(self.blob + "F9EA7D02AABB", MISSING_OBJECT_END)
        self.assert_decode_raises(self.blob + "EAEA7D02AABBE1", MISSING_OBJECT_END)

    def test_raises_on_a_vector256_with_leftover_bytes(self):
        # CredentialIDs (05 13), 37 bytes long: one hash and then 24 00000007, which
        # must not be decoded as a Sequence field
        self.assert_decode_raises(
            "051325" + "AA" * 32 + "2400000007",
            "Invalid length for Vector256: 37 bytes is not a multiple of 32.",
        )

    def test_from_blob_raises(self):
        with self.assertRaises(XRPLBinaryCodecException) as error:
            Transaction.from_blob(self.blob + "E1")
        self.assertEqual(str(error.exception), TOP_LEVEL_END)


class TestObjectAndArrayChecks(TestCase):
    def assert_raises_message(self, call, message):
        with self.assertRaises(XRPLBinaryCodecException) as error:
            call()
        self.assertEqual(str(error.exception), message)

    def test_st_object_from_parser_raises_on_a_duplicate_field(self):
        parser = BinaryParser("24000000012400000002E1")
        self.assert_raises_message(
            lambda: STObject.from_parser(parser), "Duplicate field detected: Sequence"
        )

    def test_st_object_from_parser_raises_on_an_array_end_marker(self):
        parser = BinaryParser("2400000001F1E1")
        self.assert_raises_message(
            lambda: STObject.from_parser(parser), ARRAY_END_IN_OBJECT
        )

    def test_st_object_to_json_raises_on_a_duplicate_field(self):
        st_object = STObject(bytes.fromhex("24000000012400000002"))
        self.assert_raises_message(
            st_object.to_json, "Duplicate field detected: Sequence"
        )

    def test_st_object_to_json_raises_on_an_array_end_marker(self):
        st_object = STObject(bytes.fromhex("2400000001F1"))
        self.assert_raises_message(st_object.to_json, ARRAY_END_IN_OBJECT)

    def test_st_object_to_json_raises_on_an_object_end_marker(self):
        st_object = STObject(bytes.fromhex("2400000001E12E00000005"))
        self.assert_raises_message(
            st_object.to_json, "Encountered an object end marker inside an object."
        )

    def test_st_object_from_parser_reads_to_the_end_without_an_end_marker(self):
        parser = BinaryParser("2400000001")
        self.assertEqual(STObject.from_parser(parser).to_json(), {"Sequence": 1})

    def test_st_object_from_nested_parser_raises_without_an_end_marker(self):
        parser = BinaryParser("2400000001")
        self.assert_raises_message(
            lambda: STObject.from_nested_parser(parser), MISSING_OBJECT_END
        )

    def test_st_array_from_parser_raises_without_an_end_marker(self):
        parser = BinaryParser("EA7D02AABBE1")
        self.assert_raises_message(
            lambda: STArray.from_parser(parser), MISSING_ARRAY_END
        )

    def test_st_array_from_parser_raises_on_an_element_without_an_end_marker(self):
        parser = BinaryParser("EA7D02AABB")
        self.assert_raises_message(
            lambda: STArray.from_parser(parser), MISSING_OBJECT_END
        )

    def test_st_array_from_parser_raises_on_an_object_end_marker(self):
        parser = BinaryParser("E1F1")
        self.assert_raises_message(
            lambda: STArray.from_parser(parser), OBJECT_END_IN_ARRAY
        )

    def test_st_array_from_parser_raises_on_an_element_that_is_not_an_object(self):
        parser = BinaryParser("2E0000002AF1")
        self.assert_raises_message(lambda: STArray.from_parser(parser), NOT_AN_OBJECT)

    def test_st_array_to_json_raises_on_an_object_end_marker(self):
        st_array = STArray(bytes.fromhex("E1F1"))
        self.assert_raises_message(st_array.to_json, OBJECT_END_IN_ARRAY)

    def test_st_array_to_json_raises_on_an_element_that_is_not_an_object(self):
        st_array = STArray(bytes.fromhex("2E0000002AF1"))
        self.assert_raises_message(st_array.to_json, NOT_AN_OBJECT)
