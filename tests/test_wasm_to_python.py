import unittest

from bled.decompile.to_python import to_python
from bled.wasm_entry import core
from bled.wasm_entry.to_flow import selection_flow


def module(instructions):
    """One exported (i32) -> i32 function named fee, with no local variables."""
    body = bytes([0]) + bytes.fromhex(instructions) + bytes([0x0B])
    sections = [(1, bytes.fromhex("01 60 01 7f 01 7f")), (3, bytes.fromhex("01 00")),
                (5, bytes.fromhex("01 00 01")), (7, bytes.fromhex("01 03 66 65 65 00 00")),
                (10, bytes([1, len(body)]) + body)]
    return core.lower(b"\0asm\x01\0\0\0" + b"".join(bytes([n, len(s)]) + s for n, s in sections))


class SelectionFlow(unittest.TestCase):
    def test_other_constants_and_both_comparisons(self):
        # select(37, 8, arg0 OP 13), using a different threshold and both nonzero fees.
        for op, answers in [("49", [37, 8, 8]), ("46", [8, 37, 8])]:
            with self.subTest(op=op):
                unit = module("41 25 41 08 20 00 41 0d " + op + " 1b")
                source, _, stats = to_python(selection_flow(unit, "fee"))
                self.assertEqual(stats, {"raw": 0, "raw_step": 0})
                namespace = {}
                exec(source, namespace)
                self.assertEqual([namespace["fee"](a) for a in [12, 13, 14]], answers)

    def test_arithmetic_export_outside_profile(self):
        unit = module("20 00 41 01 6a")  # arg0 + 1
        with self.assertRaisesRegex(core.Reject, "python.selection"):
            selection_flow(unit, "fee")
        with self.assertRaisesRegex(core.Reject, "python.export"):
            selection_flow(unit, "absent")
