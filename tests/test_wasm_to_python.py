import base64
import json
import shutil
import unittest

from bled.decompile.to_python import to_python
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from bled.wasm_entry import core
from bled.wasm_entry.to_flow import selection_flow
from bled.wasm_entry.to_javascript import to_javascript


def module(instructions, arity=1):
    """One exported u32 function named fee, with no extra locals."""
    body = bytes([0]) + bytes.fromhex(instructions) + bytes([0x0B])
    signature = bytes([1, 0x60, arity]) + bytes([0x7f]) * arity + bytes([1, 0x7f])
    sections = [(1, signature), (3, bytes.fromhex("01 00")),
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

    def test_subtraction_wraps_and_local_reassignment_preserves_stack_values(self):
        # Save arg0 on the stack, overwrite its slot with arg1, then subtract.
        unit = module("20 00 20 01 21 00 20 00 6b", arity=2)
        source, _, stats = to_python(selection_flow(unit, "fee"))
        self.assertEqual(stats, {"raw": 0, "raw_step": 0})
        namespace = {}
        exec(source, namespace)
        vm = core.VM(unit)
        for a, b, expected in [(0, 1, 2**32 - 1), (5000, 5000, 0), (5100, 101, 4999)]:
            self.assertEqual(namespace["fee"](a, b), expected)
            self.assertEqual(vm.call(vm.entry("fee"), [a, b]), [expected])

    def test_addition_export_outside_profile(self):
        unit = module("20 00 41 01 6a")  # arg0 + 1
        with self.assertRaisesRegex(core.Reject, "python.selection"):
            selection_flow(unit, "fee")
        with self.assertRaisesRegex(core.Reject, "python.export"):
            selection_flow(unit, "absent")

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to execute JavaScript")
    def test_both_writers_preserve_unsigned_underflow_and_equality(self):
        for instructions, arity, args, expected in [
                ("20 00 20 01 6b", 2, [0, 1], 4294967295),
                ("41 25 41 08 20 00 41 0d 46 1b", 1, [13], 37)]:
            with self.subTest(instructions=instructions):
                flow = selection_flow(module(instructions, arity), "fee")
                namespace = {}
                exec(to_python(flow)[0], namespace)
                self.assertEqual(namespace["fee"](*args), expected)
                # Import the emitted module so the test also exercises its public export.
                encoded = base64.b64encode(to_javascript(flow).encode()).decode()
                source = (f'const {{fee}} = await import("data:text/javascript;base64,{encoded}");'
                          f'console.log(JSON.stringify(fee(...{json.dumps(args)})))')
                self.assertFalse(under_pressure())
                r = run_capped(["node", "--jitless", "--input-type=module", "-e", source], 2, 30)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(json.loads(r.stdout), expected)
