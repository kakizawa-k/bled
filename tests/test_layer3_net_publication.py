"""Exercise net-receipt publication with synthetic evidence confined to a temporary directory."""

from contextlib import redirect_stdout
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "repro"))
import layer3
from layer3_docs import check_matrix_tables
from tests.test_layer3_net_runtime import fixture_receipt


@unittest.skipUnless(find_spec("lark") and find_spec("tree_sitter_language_pack"),
                     "the full 82-format publication requires the ingest extra")
class NetPublication(unittest.TestCase):
    def publish(self, root):
        matrix_path = root / "matrix.json"
        with (
            patch.object(layer3, "HERE", root / "repro"),
            patch.object(layer3, "ROOT", root),
            patch.object(sys, "argv", ["layer3.py", "--write", "--json", str(matrix_path)]),
            redirect_stdout(StringIO()),
        ):
            layer3.main()
        cells = json.loads(matrix_path.read_text(encoding="utf8"))
        native = {src for src in cells if cells[src][src] == "✓"}
        matches = sum(cells[src][dest] == "✓" for src in native for dest in native)
        for filename, ja in (("layer3-matrix.md", False), ("layer3-matrix.ja.md", True)):
            with self.subTest(filename=filename, native_formats=len(native)):
                document = (root / "docs" / filename).read_text(encoding="utf8")
                check_matrix_tables(document, layer3.cases(), cells, ja)
                self.assertIn(f"{len(native)}/82", document)
                self.assertIn(f"{matches:,}/{len(native) ** 2:,}", document)
        return {(src, dest): status for src, targets in cells.items() for dest, status in targets.items()}

    def test_only_exact_sas_deduction_witnesses_gain_native_coverage(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            receipts = root / "repro" / "layer3-net-runtime"
            receipts.mkdir(parents=True)
            before = self.publish(root)

            # This test models separate native runs. It does not run SAS or publish a measurement.
            (receipts / "sas.json").write_text(json.dumps(fixture_receipt("sas")), encoding="utf8")
            after = self.publish(root)

        outgoing = """
            javascript typescript python java csharp php ruby go c cpp rust x86 arm riscv swift kotlin
            pascal scala ocaml fortran r julia matlab sql plsql tsql plpgsql powerquery verilog
            systemverilog vhdl st gcode modelica bash perl awk cmake nix xslt xpath
        """.split()
        incoming = """
            plpgsql plsql tsql arm cobol css cuda cypher gcode metal opencl riscv sparql sql systemverilog
            verilog vhdl wgsl x86 xpath xquery xslt
        """.split()
        expected = {("sas", dest): ("S", "✓") for dest in outgoing}
        expected.update({(src, "sas"): ("T", "✓") for src in incoming})
        expected["sas", "sas"] = ("B", "✓")
        for language in ("rpg", "pli"):
            expected["sas", language] = ("B", "T")
            expected[language, "sas"] = ("B", "S")

        self.assertEqual(len(before), 82 * 82)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual({key: (value, after[key]) for key, value in before.items() if value != after[key]},
                         expected)
        # The SAS row-selection fixture still lacks a native source observation.
        self.assertEqual(after["sas", "powershell"], "S")
