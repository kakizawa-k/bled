# -*- coding: utf-8 -*-
"""Tests of `python -m bled demo`. The database-free version always runs; the PostgreSQL version runs when initdb, pg_ctl and psql are on PATH (it starts a throw-away server on 127.0.0.1)."""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bled import demo  # noqa: E402

HAVE_PG = all(shutil.which(x) for x in ("initdb", "pg_ctl", "psql"))


def run_demo(*args, fault=""):
    d = tempfile.mkdtemp(prefix="bled-demo-test-")
    before = demo.FAULT
    demo.FAULT = fault
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = demo.run(["--work", os.path.join(d, "w"), "--clean", *args])
    finally:
        demo.FAULT = before
        shutil.rmtree(d, ignore_errors=True)
    return rc, out.getvalue()


class DemoNoDb(unittest.TestCase):
    def test_no_db_passes(self):
        rc, out = run_demo("--no-db")
        self.assertEqual(rc, 0, out)
        self.assertIn("tampered bundle refused: yes", out)
        self.assertIn("differing: 0", out)


    def test_tickets_check_their_own_requests(self):
        rc, out = run_demo("--no-db", "--example", "tickets")
        self.assertEqual(rc, 0, out)
        self.assertIn("14 operations", out)
        self.assertIn("56, differing: 0", out)

    def test_never_clean_an_existing_path(self):
        with tempfile.TemporaryDirectory() as td:
            here = Path(td)
            for path in (here, here / "untouched"):
                if path != here:
                    path.write_text("keep", encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(demo.run(["--no-db", "--clean", "--work", str(here)]), 2)
                self.assertTrue(here.is_dir())
            self.assertEqual(path.read_text(encoding="utf-8"), "keep")

    def test_no_db_has_no_key_file_cache_or_postgres_discovery(self):
        with tempfile.TemporaryDirectory() as td:
            work, home = Path(td) / "work", Path(td) / "unused"
            with mock.patch.dict(os.environ, BLED_HOME=str(home)), mock.patch.object(
                    demo, "exe", side_effect=AssertionError("checked for PostgreSQL")
            ), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(demo.run(["--no-db", "--work", str(work)]), 0)
            self.assertFalse(home.exists())
            self.assertFalse(list(work.rglob("*.priv")))
            self.assertTrue((work / "seal.pub").is_file())

    def test_cannot_silently_replace_an_explicit_database(self):
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(demo.run(["--pg-bin", td]), 2)

    def test_demo_needs_no_system_socket_directory(self):
        opts = []

        def run_tool(command, **kwargs):
            if "start" in command:
                opts.extend(command[command.index("-o") + 1].split())
                return mock.Mock(returncode=1)
            return mock.Mock(returncode=0)

        with mock.patch.object(demo, "exe", side_effect=lambda _, tool: tool), \
                mock.patch.object(demo, "free_port", return_value=5498), \
                mock.patch.object(demo.subprocess, "run", side_effect=run_tool):
            rc, out = run_demo()
        self.assertEqual(rc, 1, out)
        self.assertIn("listen_addresses=127.0.0.1", opts)
        self.assertIn("unix_socket_directories=", opts)
        self.assertIn("work dir removed", out)

    def test_wrong_tamper_result_fails_the_demo(self):
        with mock.patch.object(demo, "tamper_refused", return_value=(False, "unexpected")):
            rc, out = run_demo("--no-db")
        self.assertEqual(rc, 1, out)
        self.assertNotIn("result: OK", out)


@unittest.skipUnless(HAVE_PG, "PostgreSQL tools not on PATH")
class DemoWithDb(unittest.TestCase):
    def test_tickets_http(self):
        rc, out = run_demo("--example", "tickets")
        self.assertEqual(rc, 0, out)
        self.assertIn("success 14/14", out)
        self.assertIn("other tenants' rows reached: 0", out)

    def test_full_and_cleanup_after_faults(self):
        rc, out = run_demo()
        self.assertEqual(rc, 0, out)
        self.assertIn("other tenants' rows reached: 0", out)
        for step in ("3", "5", "6"):          # an error in the middle: nothing may stay behind
            rc, out = run_demo(fault=step)
            self.assertNotEqual(rc, 0)
            self.assertIn("work dir removed", out)
            for p in [5479] + list(range(5480, 5500)) + list(range(8730, 8740)):
                self.assertFalse(demo.listening(p), "port %d still open after a fault in step %s" % (p, step))


if __name__ == "__main__":
    unittest.main()
