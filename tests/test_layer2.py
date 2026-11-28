"""Regression checks for the public observation CLI and its bounded lowering."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bled import cli, ingest
from bled.ingest.observe import lower, Unsupported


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
