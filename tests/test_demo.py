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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bled import demo  # noqa: E402

HAVE_PG = all(shutil.which(x) for x in ("initdb", "pg_ctl", "psql"))


def run_demo(*args, fault=""):
    d = tempfile.mkdtemp(prefix="bled-demo-test-")
    os.environ["BLED_DEMO_FAULT"] = fault
    demo.FAULT = fault
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = demo.run(["--work", os.path.join(d, "w"), "--clean", *args])
    finally:
        demo.FAULT = ""
        shutil.rmtree(d, ignore_errors=True)
    return rc, out.getvalue()


class DemoNoDb(unittest.TestCase):
    def test_no_db_passes(self):
        rc, out = run_demo("--no-db")
        self.assertEqual(rc, 0, out)
        self.assertIn("tampered bundle refused: yes", out)
        self.assertIn("differing: 0", out)


@unittest.skipUnless(HAVE_PG, "PostgreSQL tools not on PATH")
class DemoWithDb(unittest.TestCase):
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
