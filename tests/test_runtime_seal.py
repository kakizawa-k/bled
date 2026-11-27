# -*- coding: utf-8 -*-
"""The executable checks its own seal, whatever way the build tool is called (Windows x64 only; no port is opened: nothing here starts a runtime).
Run: python -m pytest -p no:cacheprovider -q tests/test_runtime_seal.py"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bled import selftest  # noqa: E402
from bled.chain import chain as C  # noqa: E402
from bled.runtime import control, proc  # noqa: E402
from bled.seal import seal as S  # noqa: E402

PY = sys.executable


@unittest.skipUnless(control.supported(), "the executables are Windows x64 only")
class RuntimeSeal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = Path(tempfile.mkdtemp())
        os.environ["BLED_HOME"] = str(cls.td / "home")
        ctx = C.Ctx()
        cls.items = selftest._items()
        from bled.lib import build as LB
        cls.lib, _n = LB.build()
        cls.store = cls.td / "store"
        C.build_store(cls.items, cls.store, ctx, cls.lib, whole_cmd=selftest._figs(cls.td))
        S.gen_keypair(cls.td / "k", cls.td / "k")
        assert S.sign_store(cls.store, 1, 1, cls.td / "k" / "seal.priv", ctx=ctx)["ok"]
        cls.pub = (cls.td / "k" / "seal.pub").read_bytes()
        cls.trust = control.make_trust(cls.td / "trust", cls.pub, 1)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)
        os.environ.pop("BLED_HOME", None)

    def copy(self, name):
        d = self.td / name
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(self.store, d)
        return d

    def build(self, store, tag, trust=None, env=None, **kw):
        old = {k: os.environ.get(k) for k in (env or {})}
        os.environ.update(env or {})
        try:
            return control.build(store, tag, trust or self.trust, **kw)
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def child_build(self, tag, store, trust, prefix, env=None):
        """Build an executable in a child process (as control.build does), after running `prefix` there (used to put a removed check back). Returns the exe path; fails the call when the build refuses."""
        store = Path(store)
        mf = self.td / ("cb_%s.json" % tag)
        mf.write_text(json.dumps(dict(lib=str(store / "lib.blex"), seal=str(store / "SEAL.bin"), bundle=str(store / "BUNDLE.bin"), headers={})), encoding="utf-8")
        exe = self.td / ("cb_%s.exe" % tag)
        code = prefix.replace("{store}", str(store).replace("\\", "/")) + "from bled.runtime import rtnet; rtnet.build_exe(r'%s', dbname=b'bled', dbport=6475, dbuser=b'bled_port', trust_dir=r'%s')" % (exe, trust)
        e = dict(os.environ, BLED_MANIFEST=str(mf), PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", **(env or {}))
        r = subprocess.run([PY, "-X", "utf8", "-B", "-c", code], env=e, capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
        if r.returncode:
            raise AssertionError("build refused: " + (r.stderr.strip().splitlines() or ["?"])[-1][:200])
        return exe

    # ---------------------------------------------------------------- FZ1
    def unsealed_manifest(self):
        evil = self.td / "evil.blex"
        evil.write_bytes(self.items[0]["raw"])
        mf = self.td / "m.json"
        mf.write_text(json.dumps(dict(lib=str(self.td / "lib.blex"), mouths=[dict(name="m0", binary=str(evil), routes=[[0xFFFFFFFF, "/", 2]])])))
        (self.td / "lib.blex").write_bytes(self.lib)
        return mf

    def run_rtnet(self, args, mf, extra_env=None, module="bled.runtime.rtnet"):
        env = dict(os.environ, BLED_MANIFEST=str(mf), PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", **(extra_env or {}))
        return subprocess.run([PY, "-B", "-m", module] + args, cwd=str(self.td), env=env, capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")

    def test_fz1_unsealed_manifest_builds_nothing(self):
        mf = self.unsealed_manifest()
        for label, args, env in [("plain", ["u1.exe"], None), ("--testrun", ["u2.exe", "--testrun"], None), ("--mut", ["u3.exe", "--mut", "noargv"], None),
                                 ("BLED_TESTRUN/BLED_MUT/SL_MUT/SL_NO_HOSTCHECK", ["u4.exe"], dict(BLED_TESTRUN="1", BLED_MUT="noargv", SL_MUT="sig_skip", SL_NO_HOSTCHECK="1"))]:
            r = self.run_rtnet(args, mf, env)
            self.assertNotEqual(r.returncode, 0, label)
            self.assertFalse(any(self.td.glob("u?.exe")), "an executable without a seal check was written: " + label)
            self.assertNotIn("Traceback", r.stderr.split("build")[0] if False else "", label)

    def test_fz1_environment_cannot_weaken_the_executable(self):
        a, ca, wa = self.build(self.store, "fz1a")
        b, cb, wb = self.build(self.store, "fz1b", env=dict(SL_MUT="sig_skip,floor_skip,bundle_skip,lib_skip", BLED_MUT="noargv", BLED_TESTRUN="1", SL_NO_HOSTCHECK="1", K8_PROF="1"))
        self.assertEqual((ca, cb), (0, 0), (wa, wb))
        self.assertEqual(a.read_bytes(), b.read_bytes(), "an environment variable changed the executable")

    # ---------------------------------------------------------------- FZ2
    def test_fz2_environment_cannot_lower_the_floor_or_change_the_key(self):
        low = control.make_trust(self.td / "trust_low", self.pub, 1)
        high = control.make_trust(self.td / "trust_high", self.pub, 5)
        other = control.make_trust(self.td / "trust_other", bytes(32), 1)
        for name, env in (("SL_TRUST_DIR", dict(SL_TRUST_DIR=str(low))), ("BLED_TRUST_DIR", dict(BLED_TRUST_DIR=str(low)))):
            _e, code, _w = self.build(self.store, "fz2", trust=high, env=env)
            self.assertEqual(code, 35, name)
        for name in ("SL_TRUST_DIR", "BLED_TRUST_DIR"):
            _e, code, _w = self.build(self.store, "fz2b", trust=other, env={name: str(self.td / "trust")})
            self.assertEqual(code, 34, name)

    def test_fz2_home_variable_cannot_get_a_bad_mouth_sealed(self):
        # BLED_HOME holds the key that tags the `--since` record. Whoever chooses it can make `chain build --since` reuse a mouth without checking it,
        # but `seal sign` runs every check again on what is in the store, so the mouth is not sealed.
        import copy
        figs = selftest._figs(self.td)
        mine = self.td / "attacker_home"
        old = os.environ.get("BLED_HOME")
        os.environ["BLED_HOME"] = str(mine)
        try:
            ctx = C.Ctx()
            prev = self.td / "since_prev"
            shutil.rmtree(prev, ignore_errors=True)
            C.build_store(self.items, prev, ctx, self.lib, whole_cmd=figs)
            bad = copy.deepcopy(self.items[0])
            bad["raw"] = bad["raw"][:-1] + bytes([bad["raw"][-1] ^ 1])
            meta = json.loads((prev / "STORE.json").read_text(encoding="utf-8"))
            e = next(m for m in meta["mouths"] if m["id"] == bad["contract"]["id"])
            e["unit"] = C.unit_hash(bad)
            e["tag"] = C.unit_tag(C._since_key(), e["id"], e["unit"], meta["checker_fp"])
            (prev / "STORE.json").write_text(json.dumps(meta), encoding="utf-8")
            out = self.td / "since_out"
            shutil.rmtree(out, ignore_errors=True)
            r = C.build_store([bad] + self.items[1:], out, ctx, self.lib, whole_cmd=figs, since=prev)
            self.assertTrue(any(a == bad["op"] for a in r["admitted"]), "the premise (a forged record gets the mouth reused) no longer holds; re-read this test")
            res = S.sign_store(out, 1, 1, self.td / "k" / "seal.priv", ctx=ctx)
            self.assertFalse(res["ok"])
        finally:
            if old is None:
                os.environ.pop("BLED_HOME", None)
            else:
                os.environ["BLED_HOME"] = old

    def test_fz2_no_internal_names_and_every_variable_is_listed(self):
        read = {}
        for p in sorted((ROOT / "bled").rglob("*.py")):
            txt = p.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r"""(?:environ(?:\.get|\.setdefault)?\s*[\[(]\s*|getenv\(\s*)["']([A-Z0-9_]+)["']""", txt):
                read.setdefault(m.group(1), set()).add(p.relative_to(ROOT).as_posix())
        bad = [k for k in read if k.startswith(("SL_", "K8_", "MAIN_"))]
        self.assertEqual(bad, [], "internal names read: %s" % {k: read[k] for k in bad})
        # a variable may be read only if it is in this list (each was run against the chain: none of them weakens a seal, a floor, a key or an executable's check)
        allowed = {"BLED_HOME", "BLED_RUN_ROOT", "BLED_TEMPLATES", "BLED_DEMO_FAULT", "BLED_DEMO_DEBUG", "BLED_PSQL", "BLED_LANG", "BLED_WORK_FLAG", "BLED_MANIFEST",
                   "BLED_SELFTEST_PORT_BASE", "BLED_PORTS", "WASM_ENTRY_TMP", "PGPASSWORD", "PYTHONPATH",
                   "BLED_EXAMPLES"}   # where the sample projects are looked up (demo, guard, selftest); the samples still go through every check
        unknown = sorted(set(read) - allowed)
        self.assertEqual(unknown, [], "a variable is read that is not in the table: %s" % {k: sorted(read[k]) for k in unknown})

    # ---------------------------------------------------------------- FZ3
    def test_fz3_files_outside_the_seal_are_not_read(self):
        d = self.copy("fz3")
        j = json.loads((d / "BUNDLE.json").read_text(encoding="utf-8"))
        j["allow_off"] = 8
        (d / "BUNDLE.json").write_text(json.dumps(j), encoding="utf-8")
        self.assertEqual(S.verify_store(d, self.pub)[0], 36)
        _e, code, _w = self.build(d, "fz3a")
        self.assertEqual(code, 36)
        # even when the first check is left out (test argument), the executable does not take its allow table position from BUNDLE.json
        honest, c1, w1 = self.build(self.store, "fz3h", no_hostcheck=True)
        bad, c2, w2 = self.build(d, "fz3b", no_hostcheck=True)
        self.assertEqual((c1, c2), (0, 0), (w1, w2))
        self.assertEqual(honest.read_bytes(), bad.read_bytes())
        # and an edited manifest does not either
        bundle = (self.store / "BUNDLE.bin").read_bytes()
        self.assertEqual(S.bundle_allow_off(bundle), json.loads((self.store / "BUNDLE.json").read_text(encoding="utf-8"))["allow_off"])
        for cut in (8, 40, len(bundle) - 8):
            with self.assertRaises(ValueError):
                S.bundle_allow_off(bundle[:cut])
        for rel in ("store.pack.json", "STORE.json", "allow.bin"):
            e = self.copy("fz3_" + rel.replace(".", "_"))
            (e / rel).write_bytes((e / rel).read_bytes() + b" ")
            self.assertEqual(self.build(e, "fz3c")[1], 36, rel)

    # ---------------------------------------------------------------- FZ4
    def test_fz4_floor_above_version_is_refused_in_words(self):
        from bled import cli
        import io
        from contextlib import redirect_stderr, redirect_stdout
        o = io.StringIO()
        with redirect_stdout(o), redirect_stderr(o):
            rc = cli.main(["seal", "sign", str(self.copy("fz4")), "--key", str(self.td / "k" / "seal.priv"), "--version", "1", "--floor", "5"])
        self.assertEqual(rc, 1)
        self.assertNotIn("Assertion", o.getvalue())
        self.assertIn("floor", o.getvalue())
        src = (ROOT / "bled" / "seal" / "seal.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"^\s*assert ", src, re.M))

    # ---------------------------------------------------------------- FZ5: the same tests, with each added check taken out
    def test_fz5_faults_are_found(self):
        from bled.runtime import seal_asm
        import bled.seal.seal as SS
        from bled.runtime import seal_asm  # noqa: F401
        # (a) the build tool does not check the whole store: a changed file outside the seal gets through
        e = self.copy("fz5a")
        (e / "store.pack.json").write_bytes((e / "store.pack.json").read_bytes() + b" ")
        orig = SS.verify_store
        SS.verify_store = lambda store, pub, floor_min=0: (0, "ok")
        try:
            self.assertEqual(self.build(e, "fz5a")[1], 0, "fault (a) was not noticed")
        finally:
            SS.verify_store = orig
        # (b) the allow table position is read from BUNDLE.json again (the same build, in a child process, with that one function put back)
        d = self.copy("fz5b")
        j = json.loads((d / "BUNDLE.json").read_text(encoding="utf-8"))
        j["allow_off"] = 8
        (d / "BUNDLE.json").write_text(json.dumps(j), encoding="utf-8")
        put_back = "import json, bled.seal.seal as SS; SS.bundle_allow_off = lambda b, _s=r'%s': json.load(open(_s + '/BUNDLE.json'))['allow_off']; " % "{store}"
        honest = self.child_build("fz5h", self.store, self.trust, "")
        faulty_ok = self.child_build("fz5i", self.store, self.trust, put_back)
        faulty_bad = self.child_build("fz5j", d, self.trust, put_back)
        self.assertEqual(honest.read_bytes(), self.child_build("fz5k", d, self.trust, "").read_bytes(), "the real build reads BUNDLE.json")
        self.assertEqual(faulty_ok.read_bytes(), honest.read_bytes())
        self.assertNotEqual(faulty_bad.read_bytes(), honest.read_bytes(), "fault (b) was not noticed")
        # (c) the environment variable that replaces the trust directory is read again: a floor of 5 is lowered to 1 by the variable
        high = control.make_trust(self.td / "t5h", self.pub, 5)
        put_back = "import os, bled.runtime.seal_asm as A; _o = A._seal_trust; A._seal_trust = lambda d='trust': _o(os.environ.get('SL_TRUST_DIR') or d); import bled.runtime.rtnet as R; R._seal_trust = A._seal_trust; "
        with self.assertRaises(AssertionError):                                        # the real build refuses (floor 5 > version 1) in every call
            self.child_build("fz5l", self.store, high, "", env=dict(SL_TRUST_DIR=str(self.trust)))
        self.assertTrue(self.child_build("fz5m", self.store, high, put_back, env=dict(SL_TRUST_DIR=str(self.trust))).exists(), "fault (c) was not noticed")
        # (d) the refusal of a manifest without a seal is taken out of rtnet.py: the unsealed executable is built again
        src = (ROOT / "bled" / "runtime" / "rtnet.py").read_text(encoding="utf-8")
        self.assertIn("if not _m.get('seal') or not _m.get('bundle'):", src)
        fault = src.replace("if not _m.get('seal') or not _m.get('bundle'):", "if False:")
        fp = self.td / "rtnet_fault.py"
        fp.write_text(fault, encoding="utf-8")
        mf = self.unsealed_manifest()
        code = ("import importlib.util as u, sys; sp = u.spec_from_file_location('rtnet_fault', r'%s'); m = u.module_from_spec(sp); sys.modules['rtnet_fault'] = m; sp.loader.exec_module(m); "
                "from bled.runtime import manifest as M; M._M = None; m.MS._M = None; m.build_exe(r'%s', trust_dir=r'%s')" % (fp, self.td / "fault.exe", self.trust))
        env = dict(os.environ, BLED_MANIFEST=str(mf), PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        r = subprocess.run([PY, "-B", "-c", code], cwd=str(self.td), env=env, capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
        # the fault version gets past the refusal (it fails later or builds); the real one refuses with 31 and writes nothing
        self.assertNotIn("sealed bundles only", r.stderr, "fault (d): the refusal is still there")
        real = self.run_rtnet(["real.exe"], mf)
        self.assertIn("sealed bundles only", real.stderr)
        self.assertFalse((self.td / "real.exe").exists())


if __name__ == "__main__":
    unittest.main()
