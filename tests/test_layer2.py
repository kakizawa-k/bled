"""Regression checks for the public observation CLI and its bounded lowering."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bled import cli, ingest
from bled.ingest.observe import lower, Plan, Unsupported


class LayerTwo(unittest.TestCase):
    def test_python_boundary_through_cli(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "fee.py"
            data = Path(tmp) / "amount.json"
            data.write_text("7", encoding="utf-8")
            for op, expected in ((">=", True), (">", False)):
                source.write_text('def main():\n    amount = flow.input("amount")\n'
                                  f'    free = amount {op} 7\n', encoding="utf-8")
                with redirect_stdout(StringIO()) as output:
                    self.assertEqual(cli.main(["ingest", "observe", "python", str(source), str(data)]), 0)
                self.assertIs(json.loads(output.getvalue()), expected)

    def test_extra_step_cannot_be_ignored(self):
        source = ('def main():\n    amount = flow.input("amount")\n'
                  '    free = amount >= 7\n    free = False\n')
        with self.assertRaises(Unsupported):
            lower(ingest.read("python", source))

    def test_ladder_rejects_a_coil_connected_around_the_contact(self):
        rows = json.loads((Path(__file__).resolve().parents[1] / "repro" / "layer1_cases.json").read_text(encoding="utf-8"))
        row = next(r for r in rows if r["id"] == "ladder")
        source = row["source"].replace("~", "Start")
        scan = [{"Start": False, "Enable": True}]
        self.assertEqual(lower(ingest.read("ladder", source)).execute(scan), [{"Motor": False}])
        with self.assertRaises(Unsupported):
            lower(ingest.read("ladder", source.replace(' formalParameter="OUT"', "")))
        bypassed = source.replace('refLocalId="2"', 'refLocalId="1"')
        with self.assertRaises(Unsupported):
            lower(ingest.read("ladder", bypassed))

    def test_cuda_thread_index_is_only_defined_for_single_block_probe(self):
        operation = Plan("block-store", {"n": 7})
        probe = {"buffer": [0, 0, 0], "lanes": 2, "groups": 1}
        self.assertEqual(operation.execute(probe), [7, 7, 0])
        with self.assertRaises(ValueError):
            operation.execute(dict(probe, groups=2))

    def test_workstation_record_rejects_stale_source_and_crossed_native_output(self):
        from repro import layer2_host
        directory = Path(__file__).resolve().parents[1] / "repro"

        def load(name):
            return json.loads((directory / name).read_text(encoding="utf-8"))

        hosted = load("layer2-results.json")
        fixtures = load("layer1_cases.json")
        for field in ("source_sha256", "reference"):
            local = load("layer2-vendor-host.json")
            row = next(r for r in local["cases"] if r["id"] == "cuda")
            row[field].reverse()
            with self.subTest(field=field), self.assertRaises(ValueError):
                layer2_host.check(local, hosted, fixtures)
