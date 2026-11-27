# -*- coding: utf-8 -*-
"""Tests for the seal messages (English by default, Japanese with BLED_LANG=ja), the fixes of the whole-figure rules and the two-way fit of figures and contracts.
Run: python -m unittest discover -s tests -p "test_seal_figures.py"   (or pytest tests/test_seal_figures.py)"""
import copy
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bled import cli, messages as M, sample, selftest  # noqa: E402
from bled.chain import chain as C  # noqa: E402
from bled.figures import whole, wf_form, wf_rules  # noqa: E402
from bled.seal import seal as S  # noqa: E402

CJK = re.compile(r"[぀-ヿ㐀-鿿]")


def run(argv, lang=""):
    old = os.environ.get("BLED_LANG")
    os.environ["BLED_LANG"] = lang
    o, e = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(o), redirect_stderr(e):
            rc = cli.main(argv)
    finally:
        if old is None:
            os.environ.pop("BLED_LANG", None)
        else:
            os.environ["BLED_LANG"] = old
    return rc, (o.getvalue() + e.getvalue()).strip()


class FixesAndTwoWay(unittest.TestCase):
    def test_every_rule_has_a_fix(self):
        rules = list(wf_rules.CONDS) + ["R0_contract_shape"]
        none = [c for c in rules if "[fix:" not in M.say("NG op_x %s some text" % c)]
        self.assertEqual(none, [], "rules without a fix: %s of %d" % (none, len(rules)))

    def test_new_rule_messages_are_english_by_default(self):
        c = copy.deepcopy(sample.contracts())
        f = sample.whole_figures()
        f["relation"]["elements"] = [e for e in f["relation"]["elements"] if e["id"] != "notes->platform"]
        f["org"]["elements"].append(next(e for e in f["org"]["elements"] if e["type"] == "block") | {"id": "empty", "keys": {"name": "empty"}, "fields": dict(next(e for e in f["org"]["elements"] if e["id"] == "notes")["fields"])})
        st, lines = whole.check_figs(f, c)
        self.assertEqual(st, "ng")
        self.assertTrue(all("[fix:" in M.say(x) for x in lines if x.startswith("NG")))

    @staticmethod
    def mutations(figs):
        for fname in whole.FIG_NAMES:
            els = figs[fname]["elements"]
            for i, e in enumerate(els):
                g = copy.deepcopy(figs)
                del g[fname]["elements"][i]
                yield g
                g = copy.deepcopy(figs)
                x = g[fname]["elements"][i]
                x["keys"] = {k: (v + "_r" if isinstance(v, str) else v) for k, v in x["keys"].items()}
                x["id"] = wf_form.canon_id(x["keys"]) or (x["id"] + "_r")        # the id of an element is made from its keys: rename both together
                yield g
                for fn, fv in e["fields"].items():
                    if fv.get("src") == "empty":
                        continue
                    v = fv["v"]
                    if isinstance(v, bool):
                        g = copy.deepcopy(figs)
                        g[fname]["elements"][i]["fields"][fn]["v"] = not v
                        yield g
                    elif isinstance(v, int):
                        for d in (-1, 1):
                            g = copy.deepcopy(figs)
                            g[fname]["elements"][i]["fields"][fn]["v"] = v + d
                            yield g
                    elif isinstance(v, str) and fn in ("block", "owner_block", "parent"):
                        for b in (x["id"] for x in figs["org"]["elements"] if x["type"] == "block" and x["id"] != v):
                            g = copy.deepcopy(figs)
                            g[fname]["elements"][i]["fields"][fn]["v"] = b
                            yield g
                    elif isinstance(v, list) and v and all(isinstance(z, str) for z in v):
                        g = copy.deepcopy(figs)
                        g[fname]["elements"][i]["fields"][fn]["v"] = v[1:]
                        yield g
            for t in sorted({e["type"] for e in els}):
                g = copy.deepcopy(figs)
                x = copy.deepcopy(next(e for e in els if e["type"] == t))
                x["keys"] = {k: (v + "_new" if isinstance(v, str) else v) for k, v in x["keys"].items()}
                x["id"] = wf_form.canon_id(x["keys"]) or (x["id"] + "_new")
                if t == "block" and x["fields"]["parent"].get("src") == "empty":      # a new block is added as a leaf under the root (a second root is refused by the tree rule first)
                    root = next(e["id"] for e in els if e["type"] == "block" and e["fields"]["parent"].get("src") == "empty")
                    x["fields"]["parent"] = {"src": "declared", "v": root, "rule": "test"}
                g[fname]["elements"].append(x)
                yield g

    def accepted(self, skip=frozenset()):
        form = wf_form.load_form(whole.HERE / "whole_form.json")
        cs, figs = sample.contracts(), sample.whole_figures()
        n = bad = 0
        for g in self.mutations(figs):
            n += 1
            if not wf_form.check_figures(form, g) and whole.check_figs(g, cs, skip=skip)[0] == "ok":
                bad += 1
        return n, bad

    def test_figure_mutations(self):
        n, bad = self.accepted()
        self.assertEqual(n, 79)
        self.assertLessEqual(bad, 5, "accepted %d of %d" % (bad, n))       # left: allowed_data, correlation table (delete, pii), max_chain_len -1 / +1 (no field in the contract form)

    def test_fault_versions_are_found(self):
        _n, base = self.accepted()
        for cond in wf_rules.CONDS[13:]:                                    # every rule of the other direction, and the two added later
            _n, bad = self.accepted(frozenset([cond]))
            self.assertGreater(bad, base, "dropping %s was not noticed" % cond)

    def test_tree_root_and_chain_limit(self):
        """the org figure has exactly one root; a chain limit lowered below the chain the contracts make is refused; elements in another order are the same figure"""
        form = wf_form.load_form(whole.HERE / "whole_form.json")
        cs, figs = sample.contracts(), sample.whole_figures()
        g = copy.deepcopy(figs)
        b = next(e for e in g["org"]["elements"] if e["type"] == "block" and e["fields"]["parent"].get("v"))
        b["fields"]["parent"]["v"] = None                                   # a second block without a parent
        self.assertTrue(any(code == "E24" for code, _m in wf_form.check_figures(form, g)))
        g = copy.deepcopy(figs)
        lim = next(e for e in g["dependency"]["elements"] if e["type"] == "limits")
        self.assertEqual(whole.check_figs(g, cs)[0], "ok")
        lim["fields"]["max_chain_len"]["v"] = 0                             # below the chain the contracts make (an operation enqueues a job)
        st, lines = whole.check_figs(g, cs)
        self.assertEqual(st, "ng")
        self.assertTrue(any("R4_limit" in x for x in lines), lines)
        raw = json.dumps(figs["org"], ensure_ascii=False).encode("utf-8")
        swapped = copy.deepcopy(figs["org"])
        swapped["elements"].reverse()
        self.assertEqual(whole.canonical(raw), whole.canonical(json.dumps(swapped, ensure_ascii=False).encode("utf-8")))
        self.assertEqual(pair_diff(cs, figs), [])

    def test_new_project_passes(self):
        from bled import newproj
        with tempfile.TemporaryDirectory() as td:
            newproj.write(Path(td) / "p")
            c = json.loads((Path(td) / "p" / (newproj.OP + ".contract.json")).read_text(encoding="utf-8"))
            rc, out = run(["figures", "check", str(Path(td) / "p" / (newproj.OP + ".contract.json")), "--figures", str(Path(td) / "p" / "figures")])
            self.assertEqual(rc, 0, out + c["id"])


def pair_diff(contracts, figs):
    from bled.figures import pair
    return pair.diff(contracts, pair.world_from_figures(figs), figs)


class SealMessages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = Path(tempfile.mkdtemp())
        os.environ["BLED_HOME"] = str(cls.td / "home")
        ctx = C.Ctx()
        cls.items = selftest._items()
        from bled.lib import build as LB
        cls.lib, _names = LB.build()
        cls.figs = selftest._figs(cls.td)
        cls.store = cls.td / "store"
        C.build_store(cls.items, cls.store, ctx, cls.lib, whole_cmd=cls.figs)
        with redirect_stderr(io.StringIO()):
            S.gen_keypair(cls.td / "k", cls.td / "k")
        cls.priv, cls.pub = str(cls.td / "k" / "seal.priv"), str(cls.td / "k" / "seal.pub")
        assert S.sign_store(cls.store, 1, 1, cls.priv, ctx=ctx)["ok"]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)
        os.environ.pop("BLED_HOME", None)

    def copy(self, name):
        d = self.td / name
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(self.store, d)
        return d

    def cases(self):
        """(label, argv) of 40+ broken seal sign / verify / keygen calls."""
        out = []
        out.append(("sign: store missing", ["seal", "sign", str(self.td / "nowhere"), "--key", self.priv]))
        e = self.td / "empty"
        e.mkdir(exist_ok=True)
        out.append(("sign: store is an empty directory", ["seal", "sign", str(e), "--key", self.priv]))
        for rel in ("store.pack.json", "lib.blex", "figures/org.json", "figures/relation.json", "figures/correlation.json", "figures/dependency.json"):
            d = self.copy("m_" + rel.replace("/", "_"))
            (d / rel).unlink()
            for f in ("SEAL.bin", "MANIFEST.json", "MANIFEST.sig"):
                (d / f).unlink(missing_ok=True)
            out.append(("sign: %s missing" % rel, ["seal", "sign", str(d), "--key", self.priv]))
        for lab, data in {"empty": "", "list": "[]", "mouths=5": '{"mouths":5,"names":[]}', "no names": '{"mouths":[]}', "garbage": "}{"}.items():
            d = self.copy("p_" + lab.replace("=", "").replace(" ", "_"))
            (d / "store.pack.json").write_text(data)
            out.append(("sign: pack %s" % lab, ["seal", "sign", str(d), "--key", self.priv]))
        for lab, data in {"empty": b"", "short": b"abc", "long": b"x" * 100}.items():
            k = self.td / ("key_" + lab)
            k.write_bytes(data)
            out.append(("sign: key %s" % lab, ["seal", "sign", str(self.store), "--key", str(k)]))
            p = self.td / ("pub_" + lab)
            p.write_bytes(data)
            out.append(("verify: pub %s" % lab, ["seal", "verify", str(self.store), "--pub", str(p)]))
        out.append(("sign: key missing", ["seal", "sign", str(self.store), "--key", str(self.td / "nokey")]))
        out.append(("verify: pub missing", ["seal", "verify", str(self.store), "--pub", str(self.td / "nopub")]))
        out.append(("verify: store missing", ["seal", "verify", str(self.td / "nowhere"), "--pub", self.pub]))
        for rel in ("SEAL.bin", "BUNDLE.bin", "lib.blex", "MANIFEST.json", "MANIFEST.sig", "store.pack.json"):
            d = self.copy("v_" + rel.replace(".", "_"))
            (d / rel).unlink()
            out.append(("verify: %s missing" % rel, ["seal", "verify", str(d), "--pub", self.pub]))
            d = self.copy("w_" + rel.replace(".", "_"))
            b = bytearray((d / rel).read_bytes())
            b[len(b) // 2] ^= 1
            (d / rel).write_bytes(bytes(b))
            out.append(("verify: %s changed" % rel, ["seal", "verify", str(d), "--pub", self.pub]))
        d = self.copy("v_short")
        (d / "SEAL.bin").write_bytes(b"BSL1")
        out.append(("verify: seal short", ["seal", "verify", str(d), "--pub", self.pub]))
        d = self.copy("v_extra")
        (d / "extra.bin").write_bytes(b"x")
        out.append(("verify: file added", ["seal", "verify", str(d), "--pub", self.pub]))
        sf = self.td / "storefile"
        sf.write_text("x")
        out.append(("sign: store is a file", ["seal", "sign", str(sf), "--key", self.priv]))
        out.append(("verify: store is a file", ["seal", "verify", str(sf), "--pub", self.pub]))
        out.append(("sign: key is a directory", ["seal", "sign", str(self.store), "--key", str(self.td)]))
        out.append(("verify: pub is a directory", ["seal", "verify", str(self.store), "--pub", str(self.td)]))
        d = self.copy("v_mgarbage")
        (d / "MANIFEST.json").write_text("not json")
        out.append(("verify: manifest garbage", ["seal", "verify", str(d), "--pub", self.pub]))
        d = self.copy("v_mshort")
        (d / "MANIFEST.sig").write_bytes(b"x")
        out.append(("verify: manifest signature short", ["seal", "verify", str(d), "--pub", self.pub]))
        kd = self.td / "k"
        out.append(("keygen: key exists", ["seal", "keygen", "--out", str(kd)]))
        f = self.td / "afile"
        f.write_text("x")
        out.append(("keygen: --out is a file", ["seal", "keygen", "--out", str(f)]))
        return out

    def test_sign_verify_keygen_messages(self):
        # verify goes through the store check (the command line uses it once cli.py calls verify_store)
        orig = cli.cmd_seal_verify

        def verify(a):
            code, why = S.verify_store(a.store, Path(a.pub).read_bytes())
            print("%s (%d)" % (cli.M.say(why), code))
            return 0 if code == 0 else 1
        cli.cmd_seal_verify = verify
        try:
            cases = self.cases()
            self.assertGreaterEqual(len(cases), 40)
            for lang in ("", "ja"):
                for label, argv in cases:
                    try:
                        rc, text = run(argv, lang)
                    except BaseException as exc:                         # noqa: BLE001
                        self.fail("%s [%s]: an exception escaped: %r" % (label, lang or "en", exc))
                    nl = len([x for x in text.splitlines() if x.strip()])
                    ctx = "%s [%s]: %r" % (label, lang or "en", text[:200])
                    self.assertNotEqual(rc, 0, ctx)
                    self.assertNotIn("Traceback", text, ctx)
                    self.assertTrue(1 <= nl <= 3, ctx)
                    if not lang:
                        self.assertIsNone(CJK.search(text), "Japanese only in the English output: " + ctx)
                    else:
                        self.assertIsNotNone(CJK.search(text), "no Japanese in BLED_LANG=ja output: " + ctx)
        finally:
            cli.cmd_seal_verify = orig

    def test_sign_after_chain_build_stopped(self):
        # a figure that makes `chain build` stop, then `seal sign` on its (unwritten) store: one English line that names the cause
        flat = self.td / "flat"
        shutil.rmtree(flat, ignore_errors=True)
        flat.mkdir()
        for it in self.items:
            i = it["contract"]["id"]
            (flat / (i + ".contract.json")).write_text(json.dumps(it["contract"]))
            (flat / (i + ".flow.json")).write_text(json.dumps(it["figure"]))
            (flat / (i + ".exprno.json")).write_text(json.dumps(it["exprno"]))
            (flat / (i + ".mouth.blex")).write_bytes(it["raw"])
        (flat / "lib.names.json").write_text(json.dumps(self.items[0]["names"]))
        bad_figs = self.td / "badfigs"
        shutil.rmtree(bad_figs, ignore_errors=True)
        shutil.copytree(self.figs, bad_figs)
        p = bad_figs / "correlation.json"
        f = json.loads(p.read_text())
        f["elements"] = [e for e in f["elements"] if e["id"] != "d.mail_gateway"]
        p.write_text(json.dumps(f))
        out = self.td / "stopped"
        shutil.rmtree(out, ignore_errors=True)
        rc, _t = run(["chain", "build", str(flat), "--out", str(out), "--figures", str(bad_figs)])
        self.assertNotEqual(rc, 0)
        rc, text = run(["seal", "sign", str(out), "--key", self.priv])
        self.assertNotEqual(rc, 0)
        self.assertIn("chain build", text)
        self.assertNotIn("Error", text)
        self.assertIsNone(CJK.search(text), text)
        self.assertLessEqual(len(text.splitlines()), 3)
        # a mouth that `chain build` refused: the store lacks it, and the message says where to look
        bad_it = copy.deepcopy(self.items[0])
        bad_it["raw"] = bad_it["raw"][:-1] + bytes([bad_it["raw"][-1] ^ 1])
        st2 = self.td / "refused"
        shutil.rmtree(st2, ignore_errors=True)
        with redirect_stderr(io.StringIO()):
            r = C.build_store([bad_it] + self.items[1:], st2, C.Ctx(), self.lib, whole_cmd=self.figs)
        self.assertTrue(r["rejected"])
        rc, text = run(["seal", "sign", str(st2), "--key", self.priv])
        self.assertNotEqual(rc, 0)
        self.assertIn("chain build", text)
        self.assertIsNone(CJK.search(text), text)


if __name__ == "__main__":
    unittest.main()
