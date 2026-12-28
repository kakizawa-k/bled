"""Regression checks for files, keys, logs and local process ownership."""
import contextlib
import io
import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bled import cli, demo, scan
from bled.runtime import osplat, proc
from bled.seal import seal


class LocalSafety(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_public_key_alone_is_never_overwritten(self):
        pub = self.root / "seal.pub"
        pub.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            seal.gen_keypair(self.root, self.root)
        self.assertEqual(pub.read_bytes(), b"existing")
        self.assertFalse((self.root / "seal.priv").exists())

    def test_private_values_do_not_appear_in_scan_results(self):
        marker = "ignore-" + "this-private-value"
        words = self.root / "words.json"
        words.write_text(json.dumps({"words": [marker]}), encoding="utf-8")
        data = self.root / "inputs"
        data.mkdir()
        for ext in ("html", "md", "swift", "go", "rs", "sql", "ps1", "py", "ts", "jsonl"):
            (data / ("test." + ext)).write_text("test\n" + marker + "\n", encoding="utf-8")
        for filename in (".env", ".env.local", "secret.pw", "seal.priv", "file.pem"):
            (data / filename).write_bytes(b"\xff")
        n, hits = scan.scan_dir(data, words)
        self.assertEqual(n, 15)
        self.assertEqual(sum(h[2] == "sensitive_file" for h in hits), 5)
        self.assertEqual(sum(h[2] == "word" and h[1] == 2 for h in hits), 10)
        self.assertNotIn(marker, repr(hits))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["scan", str(data), "--words", str(words)]), 1)
        self.assertNotIn(str(self.root), out.getvalue())
        self.assertNotIn(marker, out.getvalue())

    def test_scan_does_not_follow_links(self):
        link = self.root / "other.txt"
        target = self.root / "target"
        target.write_text("outside", encoding="utf-8")
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("symlinks unavailable")
        _, hits = scan.scan_dir(self.root)
        self.assertEqual([(Path(p).name, kind) for p, _, kind, *_ in hits], [(link.name, "link")])

    def test_demo_ignores_external_settings_and_restores_after_failure(self):
        observed = []
        previous, transient = secrets.token_urlsafe(), secrets.token_urlsafe()

        def check(*args):
            observed.append([k for k in os.environ if k.startswith("PG") or k == "BLED_PSQL"])
            os.environ["PGPASSWORD"] = transient
            raise RuntimeError(transient)

        values = dict(PGSERVICE="outside", PGHOSTADDR="outside", PGPASSWORD=previous, BLED_PSQL="outside")
        out = io.StringIO()
        with mock.patch.dict(os.environ, values), mock.patch.object(demo, "exe", return_value="tool"), \
                mock.patch.object(demo, "build_and_seal", return_value=(None, None, ([], b"", b""))), \
                mock.patch.object(demo, "tamper_refused", return_value=(True, "expected")), \
                mock.patch.object(demo, "db_part", side_effect=check) as database, \
                contextlib.redirect_stdout(out):
            self.assertEqual(demo.run(["--clean"]), 1)
            database.assert_called_once()
            self.assertEqual(observed, [[]])
            self.assertEqual({k: os.environ.get(k) for k in values}, values)
        self.assertNotIn(transient, out.getvalue())
        self.assertNotIn(previous, out.getvalue())

    def test_process_must_belong_to_the_exact_run(self):
        platform = osplat.Plat("windows")
        expected = "example dir/bin/bled_rt_dev.exe"
        for command in (expected + ".other", "editor " + expected, expected + " extra", ""):
            with mock.patch.object(platform, "cmdline", return_value=command):
                self.assertFalse(platform.is_image(10, expected))
        with mock.patch.object(platform, "cmdline", return_value='"' + expected + '"'):
            self.assertTrue(platform.is_image(10, expected))
        table = "example dir/dev/dev.exprno.json"
        line = 'python -m bled.devdb --port 8723 --operations "' + table + '"'
        with mock.patch.object(platform, "cmdline", return_value=line):
            self.assertTrue(platform.is_devdb(10, table))
            self.assertFalse(platform.is_devdb(10, "other/" + table))
        for command in ("editor " + line, line.replace("python", "editor"), line + " extra"):
            with mock.patch.object(platform, "cmdline", return_value=command):
                self.assertFalse(platform.is_devdb(10, table))
        for pid in (0, -1):
            with self.assertRaises(ValueError):
                platform.kill(pid)

    def test_mismatched_supervisor_does_not_get_signalled_or_erased(self):
        from bled.runtime import launcher
        marker = self.root / "mp_dev.pid"
        marker.write_text("42", encoding="ascii")
        with mock.patch.object(proc, "RUN", self.root), mock.patch.object(launcher, "pid_alive", return_value=True), \
                mock.patch.object(launcher, "_image_ok", return_value=False), mock.patch.object(osplat.P, "kill") as kill:
            with self.assertRaises(ValueError):
                launcher.stop("dev")
            kill.assert_not_called()
        self.assertEqual(marker.read_text(encoding="ascii"), "42")

    def test_stop_rechecks_only_worker_starts_without_a_matching_exit(self):
        from bled.runtime import launcher
        (self.root / "mp_dev.pid").write_text("412", encoding="ascii")
        (self.root / "mp_dev.log").write_text(
            "S1 421\nX1 421 33\n"       # exited before a restart
            "S1 422\nX2 422 0\n"        # different slot, keep the earlier start
            "S1 423\nX1 423 0\nS1 423\n"  # PID reused
            "S2 424\nX2 424 0\n",       # the last worker in this slot has exited
            encoding="ascii")
        with mock.patch.object(proc, "RUN", self.root), \
                mock.patch.object(launcher, "pid_alive", return_value=False) as alive, \
                mock.patch.object(launcher, "_sweep", return_value=[]) as sweep, \
                mock.patch.object(launcher, "port_open", return_value=False), \
                mock.patch.object(osplat.P, "kill") as kill:
            launcher.stop("dev")
            kill.assert_not_called()
            sweep.assert_called_once_with("dev")
            self.assertEqual({c.args[0] for c in alive.call_args_list}, {412, 422, 423})

    def test_unusable_ports_warn_before_startup(self):
        if not osplat.P.supported():
            self.skipTest("native runtime unavailable")
        from bled import doctor
        for first, second in (("8723", "8723"), ("99999", "8720")):
            with mock.patch.dict(os.environ, BLED_PORT=first, BLED_DB_PORT=second), \
                    mock.patch("socket.create_connection", side_effect=AssertionError("connected")):
                self.assertTrue(any(level == "WARN" and key.startswith("ports") for level, key, *_ in doctor.checks()))

    def test_runtime_limits_checked_before_writing(self):
        for tag in ("", ".", "..", "../task", "test/path", "x" * 65):
            with self.assertRaises(ValueError):
                proc.check_tag(tag)
        for workers in (0, 65):
            with self.assertRaises(ValueError):
                proc.check_workers(workers)

    def test_busy_selftest_port_is_reported_without_connecting(self):
        import socket
        from bled import selftest
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            base = occupied.getsockname()[1]
            with mock.patch.dict(os.environ, BLED_SELFTEST_PORT_BASE=str(base)), \
                    mock.patch("socket.create_connection", side_effect=AssertionError("connected")):
                with self.assertRaises(ValueError):
                    selftest._runtime_ports(proc.ALLOWED_PORTS)

    def test_both_measure_entry_points_supply_a_runnable_template(self):
        from bled.measure import __main__ as measure
        with mock.patch.dict(os.environ, BLED_TEMPLATES=""), contextlib.redirect_stdout(io.StringIO()):
            for name, invoke in (("ja", measure.main), ("en", lambda args: cli.main(["measure", *args]))):
                args = ["init", name, "--dir", str(self.root), "--lang", name]
                self.assertEqual(invoke(args), 0)
                made = {p.name for p in (self.root / name).iterdir()}
                self.assertEqual(made, {"run_checks.py", "notes.md", "HANDOFF.md", "LINES.md", "INSTRUCTIONS.md"})
                text = (self.root / name / "run_checks.py").read_text(encoding="utf-8")
                compile(text, "run_checks.py", "exec")
                self.assertNotIn("{{NAME}}", text)


if __name__ == "__main__":
    unittest.main()
