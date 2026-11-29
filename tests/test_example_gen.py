"""The tickets example is written by examples/tickets/gen.py, and the generated files are committed. A file corrected by hand and not in
gen.py is undone the next time someone runs it (this happened: 7 contracts had moved on, in their audit arguments and gate keys). This test
builds every file gen.py writes, in memory, and asks that each one equals the committed file byte for byte (line ends aside)."""
import importlib.util
import json
import unittest

from bled import paths


def _load_gen():
    here = paths.examples_dir("tickets")
    spec = importlib.util.spec_from_file_location("tickets_gen", here / "gen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return here, mod


def _text(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"      # the same as gen.dump


class TicketsGen(unittest.TestCase):
    def test_committed_files_are_what_gen_writes(self):
        here, gen = _load_gen()
        want = {}
        ops = gen.ops()
        for o in ops:
            cid, c, f, no = gen.build(o)
            want[cid + ".contract.json"] = c
            want[cid + ".flow.json"] = f
            want[cid + ".exprno.json"] = no
        for n, x in zip(("org", "relation", "correlation", "dependency"), gen.figures(ops)):
            want["figures/%s.json" % n] = x
        self.assertEqual(len(want), 14 * 3 + 4)
        differ = [name for name, obj in sorted(want.items())
                  if (here / name).read_text(encoding="utf-8").replace("\r\n", "\n") != _text(obj)]
        self.assertEqual(differ, [], "committed files that gen.py would rewrite (move the change into gen.py, or run it)")


if __name__ == "__main__":
    unittest.main()
