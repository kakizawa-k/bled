"""Process ownership checks for the measurement tools."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bled.measure import memcap


class StopOwnTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.pid_file = Path(directory.name) / "child.pid"
        self.pid_file.write_text("123")

    @patch.object(memcap, "WIN", False)
    @patch.object(memcap.sys, "platform", "darwin")
    @patch("signal.SIGKILL", 9, create=True)
    @patch.object(memcap.subprocess, "run")
    @patch.object(memcap.os, "kill")
    def test_darwin_checks_full_command_before_stopping(self, kill, run):
        run.return_value = subprocess.CompletedProcess([], 0, "python worker.py own-marker\n", "")
        self.assertEqual(memcap.stop_own(self.pid_file, "another-marker"), "refused")
        kill.assert_not_called()
        self.assertEqual(memcap.stop_own(self.pid_file, "own-marker"), "stopped")
        self.assertEqual(run.call_args.args[0], ["/bin/ps", "-ww", "-p", "123", "-o", "command="])
        kill.assert_called_once_with(123, 9)

        kill.reset_mock()
        run.return_value = subprocess.CompletedProcess([], 1, "own-marker", "")
        self.assertEqual(memcap.stop_own(self.pid_file, "own-marker"), "gone")
        run.side_effect = subprocess.TimeoutExpired("/bin/ps", 5)
        self.assertEqual(memcap.stop_own(self.pid_file, "own-marker"), "gone")
        kill.assert_not_called()

    @patch.object(memcap, "_cmdline")
    def test_requires_positive_pid_and_marker(self, cmdline):
        for pid, marker in [("0", "marker"), ("-1", "marker"), ("123", ""), ("123", " ")]:
            with self.subTest(pid=pid, marker=marker):
                self.pid_file.write_text(pid)
                self.assertEqual(memcap.stop_own(self.pid_file, marker), "refused")
        cmdline.assert_not_called()


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux resource limits")
class InheritedLimits(unittest.TestCase):
    def test_nested_limits_only_get_stricter(self):
        # The outer worker is already capped. Exercise both a looser and a
        # tighter request without changing the limit of the test runner.
        probe = """
import resource
import sys

sys.path.insert(0, sys.argv[1])
from bled.measure import memcap

parent = resource.getrlimit(resource.RLIMIT_AS)
assert 0 < parent[0] == parent[1] <= 512 << 20
soft = min(384 << 20, parent[0])
resource.setrlimit(resource.RLIMIT_AS, (soft, parent[1]))
for requested, expected in ((1.0, soft), (0.25, min(256 << 20, soft))):
    code = "import resource; print(*resource.getrlimit(resource.RLIMIT_AS))"
    r = memcap.run_capped([sys.executable, "-I", "-B", "-S", "-c", code], requested, 15)
    assert r.cap_applied and not r.timed_out and r.returncode == 0, r
    assert tuple(map(int, r.stdout.split())) == (expected, expected), r.stdout
assert resource.getrlimit(resource.RLIMIT_AS) == (soft, parent[1])
"""
        root = Path(__file__).resolve().parents[1]
        result = memcap.run_capped([sys.executable, "-I", "-B", "-S", "-c", probe, str(root)], 0.5, 45)
        self.assertTrue(result.cap_applied and not result.timed_out)
        self.assertEqual(result.returncode, 0, result.stderr)
