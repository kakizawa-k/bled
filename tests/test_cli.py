# -*- coding: utf-8 -*-
"""Tests of the command line: three-line refusals, the shape of --help, ports by argument and environment, and what goes into the package.
Run: python -m unittest tests.test_cli"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ.pop("BLED_LANG", None)
from bled import cli, clihelp, explain  # noqa: E402
from bled.runtime import proc  # noqa: E402

NOTES = ROOT / "examples" / "notes"
OP = "op_0000000a03"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = cli.main(list(argv))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue() + err.getvalue()


def three_lines(text):
    """what / where / fix lines are all there"""
    return all(re.search(r"^\s+%s " % k, text, re.M) for k in ("what", "where", "fix"))


class Refusals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = Path(tempfile.mkdtemp(prefix="bled-cli-"))
        cls.c, cls.f = NOTES / (OP + ".contract.json"), NOTES / (OP + ".flow.json")
        rc, _ = run("emit", str(cls.c), str(cls.f), "--out", str(cls.td / "w"))
        assert rc == 0
        cls.args = ("--names", str(cls.td / "w" / "lib.names.json"), "--exprno", str(cls.td / "w" / (OP + ".exprno.json")))
        cls.mouth = str(cls.td / "w" / (OP + ".mouth.blex"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)

    def conform(self, contract, flow, *extra):
        return run("conform", str(contract), str(flow), self.mouth, *self.args, *extra)

    def test_type_of_an_input_field(self):
        c = json.loads(self.c.read_text(encoding="utf-8"))
        for fl in c["input"]["fields"]:
            fl["type"] = "int"
        p = self.td / "c1.json"
        p.write_text(json.dumps(c), encoding="utf-8")
        rc, out = self.conform(p, self.f)
        self.assertEqual(rc, 1)
        self.assertTrue(three_lines(out), out)
        self.assertIn("changed from str", out)
        self.assertIn("bled emit", out)
        self.assertNotIn('["param"', out)                       # raw paths only with --verbose
        self.assertIn('["param"', self.conform(p, self.f, "--verbose")[1])

    def test_direction_of_a_condition(self):
        t = self.f.read_text(encoding="utf-8")
        p = self.td / "f2.json"
        p.write_text(json.dumps(json.loads(t.replace('"=="', '"!="', 1))), encoding="utf-8")
        rc, out = self.conform(self.c, p)
        self.assertEqual(rc, 1)
        self.assertTrue(three_lines(out), out)
        self.assertIn("opposite direction", out)

    def test_expression_not_in_the_contract(self):
        p = self.td / "f3.json"
        p.write_text(self.f.read_text(encoding="utf-8").replace("delete_note", "delete_note2"), encoding="utf-8")
        rc, out = self.conform(self.c, p)
        self.assertEqual(rc, 1)
        self.assertTrue(three_lines(out), out)
        self.assertIn("which the contract does not declare", out)

    def test_operation_not_in_the_org_figure(self):
        d = self.td / "fig4"
        shutil.copytree(NOTES / "figures", d)
        org = json.loads((d / "org.json").read_text(encoding="utf-8"))
        org["elements"] = [e for e in org["elements"] if e["id"] != "DELETE /notes/{id}"]
        (d / "org.json").write_text(json.dumps(org), encoding="utf-8")
        rc, out = run("figures", "check", "--figures", str(d), str(self.c))
        self.assertEqual(rc, 1)
        self.assertIn("not in the org figure", out)
        self.assertIn("[fix:", out)
        self.assertIsNone(re.search(r"[぀-ヿ㐀-鿿]", out), out)

    def test_change_after_the_seal(self):
        w, st = self.td / "w6", self.td / "st"
        for i in range(1, 7):
            s = "op_0000000a0%d" % i
            run("emit", str(NOTES / (s + ".contract.json")), str(NOTES / (s + ".flow.json")), "--out", str(w))
            for ext in (".contract.json", ".flow.json"):
                shutil.copy(NOTES / (s + ext), w)
        run("lib", "build", "--out", str(self.td / "lib.blex"))
        rc, out = run("chain", "build", str(w), "--out", str(st), "--figures", str(NOTES / "figures"), "--lib", str(self.td / "lib.blex"))
        self.assertEqual(rc, 0, out)
        run("seal", "keygen", "--out", str(self.td / "keys"))
        self.assertEqual(run("seal", "sign", str(st), "--key", str(self.td / "keys" / "seal.priv"))[0], 0)
        pub = str(self.td / "keys" / "seal.pub")
        self.assertEqual(run("seal", "verify", str(st), "--pub", pub)[0], 0)
        b = (st / "BUNDLE.bin").read_bytes()
        (st / "BUNDLE.bin").write_bytes(b[:-1] + bytes([b[-1] ^ 1]))
        rc, out = run("seal", "verify", str(st), "--pub", pub)
        self.assertEqual(rc, 1)
        self.assertTrue(three_lines(out), out)
        self.assertIn("BUNDLE.bin", out)
        (st / "BUNDLE.bin").write_bytes(b)
        p = st / "store.pack.json"
        p.write_text(p.read_text(encoding="utf-8").replace("note not found", "note NOT found", 1), encoding="utf-8")
        rc, out = run("seal", "verify", str(st), "--pub", pub)
        self.assertEqual(rc, 1)
        self.assertTrue(three_lines(out), out)
        self.assertIn("store.pack.json", out)
        self.assertIsNone(re.search(r"[぀-ヿ㐀-鿿]", out), out)


class Help(unittest.TestCase):
    def parsers(self):
        p = cli.build_parser()
        clihelp.attach(p)
        found = {}

        def walk(parser, path):
            for act in parser._actions:  # noqa: SLF001
                if hasattr(act, "choices") and isinstance(act.choices, dict):
                    for name, sp in act.choices.items():
                        key = (path + " " + name).strip()
                        found[key] = sp
                        walk(sp, key)
        walk(p, "")
        return found

    def test_every_command_has_what_example_and_exit_code(self):
        found = self.parsers()
        leaves = [k for k, sp in found.items() if not any(isinstance(getattr(a, "choices", None), dict) for a in sp._actions)]  # noqa: SLF001
        self.assertGreaterEqual(len(leaves), 20)
        self.assertEqual([k for k in leaves if k not in clihelp.HELP], [])
        for k in leaves:
            h = found[k].format_help()
            self.assertIn("Example:", h, k)
            self.assertIn("Exit code:", h, k)

    def test_bare_command_shows_the_first_five_minutes(self):
        rc, out = run()
        self.assertEqual(rc, 0)
        i = [out.index("bled " + w) for w in ("demo", "new", "doctor")]
        self.assertEqual(i, sorted(i))


class Ports(unittest.TestCase):
    def test_range_from_the_environment(self):
        old = os.environ.get("BLED_PORTS")
        try:
            os.environ["BLED_PORTS"] = "8745-8749"
            self.assertEqual(list(proc._allowed_ports()), [8745, 8746, 8747, 8748, 8749])  # noqa: SLF001
            for bad in ("80-90", "9000-9500", "x", "8749-8745"):
                os.environ["BLED_PORTS"] = bad
                with self.assertRaises(SystemExit):
                    proc._allowed_ports()  # noqa: SLF001
            os.environ.pop("BLED_PORTS")
            self.assertEqual(list(proc._allowed_ports()), [8720, 8721, 8722, 8723, 8724])  # noqa: SLF001
        finally:
            if old is None:
                os.environ.pop("BLED_PORTS", None)
            else:
                os.environ["BLED_PORTS"] = old

    def test_ports_by_argument_and_environment(self):
        old = os.environ.get("BLED_PORT")
        try:
            os.environ["BLED_PORT"] = "8746"
            self.assertEqual(cli._env_port("BLED_PORT", 8720), 8746)  # noqa: SLF001
            os.environ["BLED_PORT"] = "abc"
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli._env_port("BLED_PORT", 8720), 8720)  # noqa: SLF001
        finally:
            if old is None:
                os.environ.pop("BLED_PORT", None)
            else:
                os.environ["BLED_PORT"] = old
        p = cli.build_parser()
        a = p.parse_args(["dev", "up", "d", "--out", "o", "--port", "8721", "--db-port", "8724"])
        self.assertEqual((a.port, a.db_port), (8721, 8724))

    def test_the_tools_listen_on_loopback_only(self):
        for f in ("devdb/__init__.py", "devup.py", "runtime/proc.py"):
            src = (ROOT / "bled" / f).read_text(encoding="utf-8")
            self.assertNotIn("0.0.0.0", src, f)


class Package(unittest.TestCase):
    def test_entry_point_and_data_files(self):
        import tomllib
        cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(cfg["project"]["scripts"]["bled"], "bled.cli:main")
        self.assertTrue(callable(cli.main))
        data = cfg["tool"]["setuptools"]["package-data"]
        missing = []
        for f in sorted((ROOT / "bled").rglob("*")):
            if f.is_dir() or f.suffix in (".py", ".pyc") or "__pycache__" in f.parts:
                continue
            d = f.parent
            while d != ROOT and not (d / "__init__.py").is_file():
                d = d.parent
            pkg = ".".join(d.relative_to(ROOT).parts)
            rel = f.relative_to(d).as_posix()
            if not any(Path(rel).match(g) or __import__("fnmatch").fnmatch(rel, g) for g in data.get(pkg, [])):
                missing.append("%s: %s" % (pkg, rel))
        self.assertEqual(missing, [])

    def test_every_directory_with_code_is_a_package(self):
        bad = [str(d.relative_to(ROOT)) for d in (ROOT / "bled").rglob("*") if d.is_dir() and "__pycache__" not in d.parts and "data" not in d.parts and list(d.glob("*.py")) and not (d / "__init__.py").is_file()]
        self.assertEqual(bad, [])


class ExitCodes(unittest.TestCase):
    def test_a_refused_mouth_makes_the_build_fail_and_nothing_is_sealed(self):
        """one refused mouth (here: a copy of a contract under another file name = two operations with one contract id): `chain build` exits 1, writes no bundle, and `seal sign` does not seal"""
        td = Path(tempfile.mkdtemp(prefix="bled-cli-"))
        try:
            run("emit", "--all", str(NOTES), "--out", str(td / "w"))
            for f in NOTES.glob("*.json"):
                if f.name.startswith("op_") and f.name.endswith((".contract.json", ".flow.json")):
                    shutil.copy(f, td / "w")
            one = sorted((td / "w").glob("op_*.contract.json"))[0].name[:-len(".contract.json")]
            for ext in (".contract.json", ".flow.json", ".exprno.json", ".mouth.blex"):
                shutil.copy(td / "w" / (one + ext), td / "w" / ("zz_copy" + ext))
            run("lib", "build", "--out", str(td / "lib.blex"))
            rc, out = run("chain", "build", str(td / "w"), "--out", str(td / "st"), "--lib", str(td / "lib.blex"), "--figures", str(NOTES / "figures"))
            self.assertEqual(rc, 1, out)
            self.assertIn("not one-to-one", out)
            self.assertFalse((td / "st" / "store.pack.json").exists())
            run("seal", "keygen", "--out", str(td / "k"))
            rc, out = run("seal", "sign", str(td / "st"), "--key", str(td / "k" / "seal.priv"))
            self.assertEqual(rc, 1, out)
            self.assertFalse((td / "st" / "SEAL.bin").exists())
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_chain_build_without_figures_is_not_ok(self):
        td = Path(tempfile.mkdtemp(prefix="bled-cli-"))
        try:
            run("emit", "--all", str(NOTES), "--out", str(td / "w"))
            for f in NOTES.glob("*.json"):
                if f.name.startswith("op_") and f.name.endswith((".contract.json", ".flow.json")):
                    shutil.copy(f, td / "w")
            run("lib", "build", "--out", str(td / "lib.blex"))
            rc, out = run("chain", "build", str(td / "w"), "--out", str(td / "st"), "--lib", str(td / "lib.blex"))
            self.assertEqual(rc, 1)
            self.assertIn("whole figures absent", out)
            self.assertEqual(out.count("whole figures absent:"), 1)       # told once
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_a_refusal_of_the_build_is_told_once(self):
        td = Path(tempfile.mkdtemp(prefix="bled-cli-"))
        try:
            run("emit", "--all", str(NOTES), "--out", str(td / "w"))
            for f in NOTES.glob("op_*.json"):
                shutil.copy(f, td / "w")
            (td / "lib.blex").write_bytes(b"BLIB-not-the-library")
            rc, out = run("chain", "build", str(td / "w"), "--out", str(td / "st"), "--figures", str(NOTES / "figures"), "--lib", str(td / "lib.blex"))
            self.assertEqual(rc, 1)
            self.assertEqual(out.count("differs from the one built from this package's source"), 1, out)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_scan_of_a_missing_directory(self):
        self.assertEqual(run("scan", "no-such-dir-here")[0], 2)

    def test_emit_all(self):
        td = Path(tempfile.mkdtemp(prefix="bled-cli-"))
        try:
            rc, out = run("emit", "--all", str(NOTES), "--out", str(td))
            self.assertEqual(rc, 0, out)
            self.assertIn("emitted 6 mouth(s)", out)
            self.assertEqual(len(list(td.glob("*.mouth.blex"))), 6)
            bad = td / "bad"
            bad.mkdir()
            (bad / "op_x.contract.json").write_text((NOTES / (OP + ".contract.json")).read_text(encoding="utf-8"), encoding="utf-8")
            rc, out = run("emit", "--all", str(bad), "--out", str(td / "o2"))
            self.assertEqual(rc, 2)
            self.assertIn("no op_x.flow.json next to it", out)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_type_change_is_named(self):
        td = Path(tempfile.mkdtemp(prefix="bled-cli-"))
        try:
            run("emit", str(NOTES / (OP + ".contract.json")), str(NOTES / (OP + ".flow.json")), "--out", str(td))
            c = json.loads((NOTES / (OP + ".contract.json")).read_text(encoding="utf-8"))
            c["input"]["fields"][0]["type"] = "int"
            (td / "c.json").write_text(json.dumps(c), encoding="utf-8")
            rc, out = run("conform", str(td / "c.json"), str(NOTES / (OP + ".flow.json")), str(td / (OP + ".mouth.blex")),
                          "--names", str(td / "lib.names.json"), "--exprno", str(td / (OP + ".exprno.json")))
            self.assertEqual(rc, 1)
            self.assertIn("changed from str", out)
            self.assertIn("to int", out)
        finally:
            shutil.rmtree(td, ignore_errors=True)


class Paths(unittest.TestCase):
    def test_examples_dir(self):
        from bled import paths
        self.assertTrue((paths.examples_dir("notes") / "world.sql").is_file())
        old = os.environ.get("BLED_EXAMPLES")
        try:
            os.environ["BLED_EXAMPLES"] = tempfile.gettempdir()
            self.assertTrue(paths.have_examples("notes"))                  # falls through to the source tree
            self.assertFalse(paths.have_examples("no-such-sample"))
            with self.assertRaises(paths.ExamplesNotFound) as cm:
                paths.examples_dir("no-such-sample")
            self.assertIn("BLED_EXAMPLES", str(cm.exception))
            self.assertIn("get the source", str(cm.exception))
        finally:
            if old is None:
                os.environ.pop("BLED_EXAMPLES", None)
            else:
                os.environ["BLED_EXAMPLES"] = old


class EveryRefusalHasAFix(unittest.TestCase):
    def test_messages(self):
        from bled import messages as M, selftest
        from bled.chain import chain as C
        ctx, items = C.Ctx(), selftest._items()  # noqa: SLF001
        cjk = re.compile(r"[　-ヿ㐀-鿿＀-￯]")
        n = bad = 0
        for it in items:
            for _name, _kind, mc, mf, mraw in selftest._mutants(it):  # noqa: SLF001
                for _s, st, m in C.admit(dict(it, contract=mc, figure=mf, raw=mraw), ctx)["stages"]:
                    if st == C.OK:
                        continue
                    for part in str(m).split("; "):
                        n += 1
                        en = M.localize_stage(part)
                        bad += ("[fix:" not in en) or bool(cjk.search(en))
        self.assertGreater(n, 100)
        self.assertEqual(bad, 0)


if __name__ == "__main__":
    unittest.main()
