"""Exercise the public workflow without a database, ports or pre-existing keys."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bled import cli, newproj, project
from bled.seal import seal


def call(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = cli.main(list(map(str, args)))
    return rc, out.getvalue()


def put(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def get(path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.p, self.store = self.root / "a shop 日本語", self.root / "store"
        self.contract = self.p / (newproj.OP + ".contract.json")
        self.flow = self.p / (newproj.OP + ".flow.json")
        self.db, self.request = self.p / "dev.db.json", self.p / "request.json"
        self.home = self.root / "no user settings"
        self.enterContext(mock.patch.dict(os.environ, BLED_LANG="en", BLED_HOME=str(self.home)))

    def ok(self, *args):
        rc, out = call(*args)
        self.assertEqual(rc, 0, out)
        return out

    def test_new_run_edit_repeat(self):
        with mock.patch("socket.socket", side_effect=AssertionError("network access")):
            out = self.ok("new", self.p, "--run")
            self.assertIn("Trial seal verified", out)
            self.assertIn("status: 200", out)
            self.assertEqual(json.loads(out.splitlines()[-1])["items"][1]["title"], "second")
            self.assertFalse(list(self.p.rglob("*.priv")))
            self.assertFalse(self.home.exists())
            self.db.write_text(self.db.read_text(encoding="utf-8").replace("second", "変更"), encoding="utf-8")
            before = snapshot(self.p)
            self.assertIn("変更", self.ok("run", self.p))
            self.assertEqual(call("new", self.p, "--run")[0], 2)
            self.assertEqual(snapshot(self.p), before)
            self.assertFalse(self.home.exists())

    def test_second_route_and_same_numbers(self):
        self.ok("new", self.p)
        import runpy
        example = Path(__file__).resolve().parents[1] / "examples" / "add_operation.py"
        add_operation = runpy.run_path(str(example))["add_operation"]
        add_operation(self.p)
        with self.assertRaises(ValueError):
            add_operation(self.p)
        before = snapshot(self.p)
        rc, out = call("build", self.p, "--out", self.store)
        self.assertEqual(rc, 1, out)
        self.assertIn("/items/recent", out)
        self.assertFalse(self.store.exists())
        self.assertEqual(snapshot(self.p), before)
        self.ok("figures", "emit", self.p)
        self.assertIn("first", self.ok("run", self.p))
        out = self.ok("run", self.p, "--input", '{"method":"GET","path":"/items/recent?q=x"}')
        self.assertIn("second", out)
        self.assertNotIn("first", out)
        self.assertIn("status: 404", self.ok("run", self.p, "--input", '{"method":"GET","path":"/absent"}'))
        self.assertIn("status: 405", self.ok("run", self.p, "--input", '{"method":"POST","path":"/items"}'))

    def test_missing_invalid_and_stale_sources_never_run(self):
        self.ok("new", self.p)
        bad = get(self.flow)
        bad["main"]["steps"][1]["v"][1] = "typo"
        for path, data in (
            (self.flow, json.dumps(bad)),
            (self.p / "figures" / "org.json", "[]"),
            (self.p / "figures" / "world.json", None),
            (self.flow, None),
            (self.contract, None),
            (self.contract, "{"),
            (self.p / "orphan.flow.json", "{}"),
            (self.p / (newproj.OP + ".exprno.json"), "{}"),
            (self.request, "[]"),
            (self.request, '{"method":"GET","path":"/items","path":"/other"}'),
            (self.request, '{"method":"GET","path":null}'),
            (self.db, '{"query":{"cols":42}}'),
            (self.db, '{"list_item":{}}'),
            (self.db, '{"list_items":{"col":["typo"]}}'),
            (self.db, '{"list_items":{"cols":[{}]}}'),
            (self.db, '{"9999":{}}'),
            (self.db, '{"ctx":{},"10":{}}'),
            (self.request, '{"method":"GET","path":"/items","body":1e999}'),
            (self.request, '{"method":"GET","path":"/items","headers":{"key":"x","Key":"y"}}'),
        ):
            with self.subTest(path=path.name, data=str(data)[:16]):
                original = path.read_bytes() if path.exists() else None
                if data is None:
                    path.unlink()
                else:
                    path.write_text(data, encoding="utf-8")
                with mock.patch("bled.runref.run_mouth", side_effect=AssertionError("executed")):
                    rc, out = call("run", self.p)
                self.assertIn(rc, (1, 2), out)
                self.assertNotIn("status: 200", out)
                if path == self.flow and data:
                    self.assertIn("F20", out)
                if original is not None:
                    path.write_bytes(original)
                else:
                    path.unlink()

    def test_ambiguous_json_is_rejected_consistently_before_update(self):
        self.ok("new", self.p)
        for path in (self.contract, self.p / "figures" / "world.json", self.p / "figures" / "org.json"):
            with self.subTest(name=path.name):
                original = path.read_text(encoding="utf-8")
                self.assertIn('"form"', original)
                path.write_text(original.replace("{", '{"form":"wrong",', 1), encoding="utf-8")
                before = snapshot(self.p)
                commands = [("run", self.p), ("figures", "check", self.p), ("figures", "emit", self.p)]
                if path == self.contract:
                    commands.append(("contract", "check", path))
                for args in commands:
                    self.assertIn(call(*args)[0], (1, 2), args)
                    self.assertEqual(snapshot(self.p), before)
                path.write_text(original, encoding="utf-8")

    def test_unsigned_build_and_separate_approval(self):
        self.ok("new", self.p)
        self.ok("build", self.p, "--out", self.store)
        self.assertFalse((self.store / "SEAL.bin").exists())
        self.assertEqual(call("run", self.store)[0], 2)
        before = snapshot(self.store)
        self.assertEqual(call("build", self.p, "--out", self.store)[0], 2)
        self.assertEqual(snapshot(self.store), before)
        keys = self.root / "approved"
        self.ok("seal", "keygen", "--out", keys)
        args = ("run", self.store, "--input", self.request, "--db", self.db, "--pub", keys / "seal.pub")
        self.assertEqual(call(*args)[0], 1)
        self.ok("seal", "sign", self.store, "--key", keys / "seal.priv")
        self.ok("seal", "verify", self.store, "--pub", keys / "seal.pub")
        self.assertIn("status: 200", self.ok(*args))
        self.assertEqual(call(*args, "--lib", self.store / "lib.blex")[0], 2)
        wrong = self.root / "unknown"
        self.ok("seal", "keygen", "--out", wrong)
        with mock.patch("bled.runref.run_mouth", side_effect=AssertionError("executed")):
            self.assertEqual(call(*args[:-1], wrong / "seal.pub")[0], 1)
            for rel in ("BUNDLE.bin", "lib.blex", "store.pack.json", "figures/org.json", "SEAL.bin", "MANIFEST.sig"):
                path = self.store / rel
                saved = path.read_bytes()
                path.write_bytes(saved[:-1] + bytes([saved[-1] ^ 1]))
                self.assertEqual(call(*args)[0], 1, rel)
                path.write_bytes(saved)
            (self.store / "unexpected").write_text("extra", encoding="utf-8")
            self.assertEqual(call(*args)[0], 1)

    def test_execute_only_the_verified_snapshot(self):
        self.ok("new", self.p)
        _, pub = project.trial(self.p, self.store)
        path = self.store / "BUNDLE.bin"
        original = path.read_bytes()
        read = seal.store_read

        def swap_after_read(*args, **kwargs):
            snap = read(*args, **kwargs)
            path.write_bytes(b"changed on disk")
            return snap

        with mock.patch.object(seal, "store_read", side_effect=swap_after_read) as capture:
            image = project.verified(self.store, pub)
            capture.assert_called_once()
        self.assertEqual(image[2], original)
        self.assertEqual(project.run(image, get(self.request), get(self.db), 30_000_000)["status"], 200)
        code, _, snap = seal.read_verified_store(self.store, pub)
        self.assertEqual(code, 33)
        self.assertIsNone(snap)

    def test_calls_and_scan_do_not_echo_input(self):
        self.ok("new", self.p)
        sentinel = "local-" + "private-value"
        put(self.request, {"method": "GET", "path": "/items", "ticket": sentinel})
        out = self.ok("run", self.p, "--calls")
        self.assertIn("call: 10 ", out)
        self.assertNotIn(sentinel, out)
        words = self.root / "words.json"
        put(words, {"words": [sentinel]})
        rc, out = call("scan", self.p, "--words", words)
        self.assertEqual(rc, 1, out)
        self.assertIn("request.json", out)
        self.assertNotIn(sentinel, out)


if __name__ == "__main__":
    unittest.main()
