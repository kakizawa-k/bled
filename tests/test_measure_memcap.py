"""Process ownership checks for the measurement tools."""
import subprocess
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
