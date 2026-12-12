"""Regression tests for the shared Prusa ANFC tag decoder."""

import hashlib
import subprocess
import unittest
from pathlib import Path

from host.prusa_nfc import tag_decoder
from host.prusa_nfc.tag_decoder import decode_tag, TagDecodeError


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/prusa_polyterra.bin"
UID = "E004010866073075"
SHA256 = "ade83774d64537f13ebcf0dfb07259e0d38e412c56ca93224f5640e03e10ee24"


class PrusaTagDecoderTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        subprocess.run(
            ["bash", str(ROOT / "host/prusa_nfc/build_decoder.sh")],
            cwd=ROOT,
            check=True,
        )
        tag_decoder._load_decoder.cache_clear()
        cls.raw = FIXTURE.read_bytes()

    def decode(self, data=None, uid=UID,
               reader_id="prusa-anfc-test", firmware="test"):
        return decode_tag(
            self.raw if data is None else data,
            uid,
            reader_id=reader_id,
            firmware=firmware,
        )

    def assert_decode_error(self, code, **kwargs):
        with self.assertRaises(TagDecodeError) as ctx:
            self.decode(**kwargs)
        self.assertEqual(ctx.exception.code, code)

    def test_fixture_integrity(self):
        self.assertEqual(len(self.raw), 315)
        self.assertEqual(
            hashlib.sha256(self.raw).hexdigest(),
            SHA256,
        )

    def test_valid_openprinttag(self):
        result = self.decode()
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(
            result["instance_uuid"],
            "b03c5520-d778-5153-af47-0b70e0bb2535",
        )
        self.assertEqual(result["filament_diameter"], 1.75)
        self.assertAlmostEqual(result["density"], 1.24023438)
        self.assertEqual(result["nominal_netto_full_weight"], 1000)
        self.assertEqual(result["actual_netto_full_weight"], 150)
        self.assertEqual(result["empty_container_weight"], 150)
        self.assertEqual(result["min_print_temperature"], 215)
        self.assertEqual(result["min_bed_temperature"], 50)
        self.assertEqual(result["color_rgba"], "#000000FF")

    def test_uid_preserved(self):
        self.assertEqual(self.decode()["uid"], UID)

    def test_reader_metadata(self):
        result = self.decode(
            reader_id="regression-reader",
            firmware="regression-firmware",
        )
        self.assertEqual(result["reader_id"], "regression-reader")
        self.assertEqual(result["firmware"], "regression-firmware")

    def test_empty_data(self):
        self.assert_decode_error(1, data=b"")

    def test_truncated_data(self):
        for size in (1, 4, 8, 64, 128, 314):
            with self.subTest(size=size):
                self.assert_decode_error(1, data=self.raw[:size])

    def test_non_openprinttag(self):
        self.assert_decode_error(3, data=b"\x00" * 315)

    def test_invalid_uid(self):
        for uid in ("", "1234", UID.lower(), "G" * 16, UID + "0"):
            with self.subTest(uid=uid):
                self.assert_decode_error(4, uid=uid)

    def test_invalid_metadata(self):
        self.assert_decode_error(4, reader_id="reader\0invalid")
        self.assert_decode_error(4, firmware="firmware\0invalid")

    def test_repeated_decoding(self):
        expected = self.decode()
        for _ in range(100):
            self.assertEqual(self.decode(), expected)

    def test_recovery_after_error(self):
        expected = self.decode()
        self.assert_decode_error(1, data=b"")
        self.assert_decode_error(3, data=b"\x00" * 315)
        self.assert_decode_error(4, uid="INVALID")
        self.assertEqual(self.decode(), expected)


if __name__ == "__main__":
    unittest.main()
