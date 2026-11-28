"""The three vendor fee outputs preserve the bounded Bled subtraction."""
from importlib.util import find_spec
import unittest
from unittest.mock import patch

from bled.ingest import read, sas_net_input
from bled.ingest.export import export_unit
from bled.ingest.observe import Plan, Unsupported, lower


class VendorNetExports(unittest.TestCase):
    @unittest.skipUnless(find_spec("lark"), "requires the fragment grammar")
    def test_roundtrip_from_another_dialect(self):
        for fee in (1, 7, 8, 9):
            unit = read("plsql", f"BEGIN net := amount - {fee}; END;")
            for dest in ("rpg", "pli", "sas"):
                with self.subTest(fee=fee, dest=dest):
                    text = export_unit(unit, dest)
                    restored = lower(read(dest, text))
                    self.assertEqual(restored, lower(unit))
                    for amount in (-2**30, -1, 0, fee - 1, fee, fee + 1, 2**30):
                        self.assertEqual(restored.execute(amount), amount - fee)

    @unittest.skipUnless(find_spec("lark"), "requires the fragment grammar")
    def test_dialect_specific_fee_limits(self):
        for fee in (0, 10, 2**30):
            unit = read("sas", sas_net_input.source(fee))
            roundtrip = lower(read("sas", export_unit(unit, "sas")))
            self.assertEqual(roundtrip, lower(unit))
            self.assertEqual(roundtrip.execute(-2**30), -2**30 - fee)
            for dest in ("rpg", "pli"):
                with self.subTest(fee=fee, dest=dest), self.assertRaises(Unsupported):
                    export_unit(unit, dest)

    def test_rejects_incomplete_and_noninteger_plans(self):
        for dest in ("rpg", "pli", "sas"):
            for args in ({}, {"n": 7, "other": 1}, {"n": True}, {"n": "7"}, {"n": -1}, {"n": 2**30 + 1}):
                with self.subTest(dest=dest, args=args), patch("bled.ingest.export.lower",
                        return_value=Plan("subtract", args)), self.assertRaises(Unsupported):
                    export_unit({}, dest)

    @unittest.skipUnless(find_spec("lark"), "requires the fragment grammar")
    def test_original_declarations_and_filter(self):
        originals = {
            "rpg": "dcl-s amount packed(7:2);",
            "pli": "dcl amount fixed decimal(8,2);",
            "sas": "data big; set orders; where amount >= 7; run;",
        }
        for dest, source in originals.items():
            with self.subTest(dest=dest):
                self.assertEqual(export_unit(read(dest, source), dest), source)
