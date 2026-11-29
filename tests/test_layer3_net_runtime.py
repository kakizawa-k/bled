"""Exercise the vendor receipt contract with test-only data, never write a published receipt."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "repro"))
import layer3_net_runtime as net
from bled.ingest import sas_net_input, vendor_net_inputs
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest


def fixture_receipt(language):
    """Fabricated in-memory example used solely for testing receipt validation."""
    inputs, expected = vectors("subtract")
    source = (sas_net_input.source if language == "sas"
              else lambda n: vendor_net_inputs.source(language, n))
    hashes = [digest(source(fee)) for fee in (7, 8)]
    control_inputs = [-2**30, -1, 0, 8, 9, 10, 2**30]
    observations = [x - 9 for x in control_inputs]
    label = {"sas": "SAS 9.04.01M8P05152023", "rpg": "IBM i ILE RPG V7R5",
             "pli": "IBM Enterprise PL/I for z/OS 6.1"}[language]
    return dict(id=language, kind="subtract", method="separate-run", source=hashes, output=list(hashes),
                inputs_sha256=input_digest(inputs), source_runtime=label, output_runtime=label,
                source_values=deepcopy(expected), output_values=deepcopy(expected),
                control=dict(deduction=9, source_sha256=digest(source(9)), output_sha256=digest(source(9)),
                             inputs=control_inputs, source_values=observations, output_values=list(observations)))


class NetRuntime(unittest.TestCase):
    def setUp(self):
        # Compact test slice of the upstream validated witness summaries.
        ids = ("sas", "rpg", "pli", "plsql", "sql", "c", "apex", "ruby")
        self.cells = {src: {dest: "–" for dest in ids} for src in ids}
        self.cells["sas"]["rpg"] = "B"
        self.cells["rpg"]["sas"] = "B"
        self.cells["rpg"]["pli"] = "B"
        self.cells["sql"]["sas"] = "T"
        self.cells["sas"]["sql"] = "S"
        self.cells["c"]["sas"] = "T"
        self.cells["sas"]["apex"] = "S"
        self.cells["ruby"]["sas"] = "✓"
        self.base = {("plsql", "sas"): "T", ("plsql", "rpg"): "T"}
        self.alt = [dict(language="sql", kind="subtract", unmeasured_targets=["sas", "rpg"]),
                    dict(language="ruby", kind="subtract", unmeasured_targets=["sas"]),
                    dict(language="c", kind="counter", unmeasured_targets=["sas"])]
        self.pending = [
            dict(language=src, kind="subtract", source_sha256=list(net.NET_TARGET_HASHES[src]),
                 inputs_sha256=input_digest(vectors("subtract")[0]), observed_targets=["sql"],
                 unmeasured_targets=["rpg", "pli", "sas"])
            for src in ("sas", "rpg", "pli")
        ]

    def run_receipts(self, receipts):
        return net.apply(self.cells, receipts, self.base, self.alt, self.pending)

    def test_empty_supplement(self):
        self.assertEqual(self.run_receipts([]), (self.cells, set()))

    @unittest.skipUnless(find_spec("lark"), "requires the optional fragment parser")
    def test_one_dialect_promotes_only_its_evidenced_net_programs(self):
        initial = deepcopy(self.cells)
        updated, pairs = self.run_receipts([fixture_receipt("sas")])
        self.assertEqual(pairs, {("plsql", "sas"), ("sql", "sas"), ("ruby", "sas"),
                                 ("sas", "sql"), ("sas", "sas")})
        self.assertTrue(all(updated[src][dst] == "✓" for src, dst in pairs))
        self.assertEqual(updated["sas"]["rpg"], "T")
        self.assertEqual(updated["rpg"]["sas"], "S")
        self.assertEqual(updated["rpg"]["pli"], "B")
        self.assertEqual(updated["c"]["sas"], "T")
        self.assertEqual(updated["sas"]["apex"], "S")
        self.assertEqual(self.cells, initial)

    @unittest.skipUnless(find_spec("lark"), "requires the optional fragment parser")
    def test_two_dialects_allow_both_directions(self):
        updated, pairs = self.run_receipts([fixture_receipt("sas"), fixture_receipt("pli")])
        for pair in (("pli", "sas"), ("sas", "pli"), ("pli", "pli"), ("sas", "sas")):
            self.assertIn(pair, pairs)
            self.assertEqual(updated[pair[0]][pair[1]], "✓")
        self.assertNotIn(("rpg", "pli"), pairs)
        self.assertEqual(updated["rpg"]["pli"], "S")

    @unittest.skipUnless(find_spec("lark"), "requires the optional fragment parser")
    def test_receipt_integrity(self):
        good = fixture_receipt("sas")
        for field in tuple(good):
            with self.subTest(missing=field), self.assertRaises(ValueError):
                net.validate({key: value for key, value in good.items() if key != field})
        for field, value in (("method", "readback"), ("id", "apex"), ("kind", "counter"),
                             ("source", list(reversed(good["source"]))), ("output", good["output"][:1]),
                             ("source_runtime", "CPython 3.12"), ("output_runtime", "SAS"),
                             ("inputs_sha256", "0"*64)):
            with self.subTest(changed=field), self.assertRaises(ValueError):
                net.validate({**good, field: value})
        for field in ("source_values", "output_values"):
            bad = deepcopy(good)
            bad[field][0][3] = False  # Would compare equal to integer zero in ordinary Python.
            with self.subTest(changed=field), self.assertRaises(ValueError):
                net.validate(bad)
        for field, value in (("deduction", 8), ("inputs", good["control"]["inputs"][:-1]),
                             ("source_sha256", "1"*64), ("output_sha256", good["output"][0]),
                             ("source_values", []), ("output_values", [])):
            with self.subTest(control=field), self.assertRaises(ValueError):
                net.validate({**good, "control": {**good["control"], field: value}})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_receipts([good, good])
        self.pending[0]["source_sha256"].reverse()
        with self.assertRaisesRegex(ValueError, "no matching assessed source"):
            self.run_receipts([good])
