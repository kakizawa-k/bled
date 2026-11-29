"""Check the Base SAS batch observation protocol, without emulating the SAS runtime."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "repro"))
import layer3_sas_net_runtime as sas


class SasNetRuntime(TestCase):
    def test_log_requires_one_actual_release_clean_condition_and_completion(self):
        release = "BLED_SAS_RELEASE=9.04.01M8P01182023\n"
        end = "BLED_SAS_END=0\n"
        self.assertEqual(sas._release(release + end), "SAS 9.04.01M8P01182023")
        for log in (release, end, end + end, release * 2 + end, release + end * 2,
                    "BLED_SAS_RELEASE=&sysvlong4\n" + end, release + "BLED_SAS_END=4",
                    release + "ERROR 22-322: Invalid syntax\n" + end):
            with self.subTest(log=log), self.assertRaises(ValueError):
                sas._release(log)

    def test_observation_requires_one_numeric_net_column_and_one_integer(self):
        self.assertEqual(sas._net("NET           1\n", "       -1\n"), -1)
        for schema, values in (("NET 2", "0"), ("AMOUNT 1", "0"), ("NET 1\nOTHER 1", "0"),
                               ("NET 1", ""), ("NET 1", "0\n1"), ("NET 1", "."), ("NET 1", "7.5")):
            with self.subTest(schema=schema, values=values), self.assertRaises(ValueError):
                sas._net(schema, values)

    def test_missing_runtime_never_replaces_a_receipt_or_creates_its_directory(self):
        with TemporaryDirectory() as tmp, patch.object(sas.shutil, "which", return_value=None):
            existing = Path(tmp) / "existing.json"
            existing.write_bytes(b"previous measurement")
            missing = Path(tmp) / "new" / "sas.json"
            for target in (existing, missing):
                with self.subTest(target=target), patch("sys.stderr"), self.assertRaises(SystemExit) as exc:
                    sas.main(["--out", str(target)])
                self.assertNotEqual(exc.exception.code, 0)
            self.assertEqual(existing.read_bytes(), b"previous measurement")
            self.assertFalse(missing.parent.exists())
