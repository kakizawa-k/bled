# -*- coding: utf-8 -*-
"""The sandbox's exit codes (Linux lxsb.py) and the seal check's exit codes do not overlap, read from the one table in control.py.
No port is opened and nothing is run: the Linux parts are only imported and assembled to bytes (this works on any OS)."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bled.runtime import control  # noqa: E402


class ExitCodes(unittest.TestCase):
    def test_sandbox_and_seal_codes_do_not_overlap(self):
        self.assertEqual(set(control.SEAL_CODES) & set(control.SANDBOX_CODES), set())
        self.assertEqual(len(set(control.SANDBOX_CODES)), len(control.SANDBOX_CODES))
        self.assertTrue(all(0 < c < 256 for c in control.SEAL_CODES + control.SANDBOX_CODES))

    def test_sandbox_labels_come_from_the_table(self):
        """Every exit label the sandbox code jumps to is a code in SANDBOX_CODES (no stray 31-37 left)."""
        import re
        from bled.runtime import lxsb
        src = Path(lxsb.__file__).read_text(encoding="utf-8")
        used = {int(m) for m in re.findall(r"'lxsb_f(\d+)'", src)}
        self.assertTrue(used)
        self.assertLessEqual(used, set(control.SANDBOX_CODES))
        self.assertIs(lxsb.SANDBOX_CODES, control.SANDBOX_CODES)

    def test_linux_parts_assemble_an_elf(self):
        from bled.runtime import elf, lxos, lxsb, winos  # noqa: F401
        self.assertTrue(hasattr(lxos.LxOS, "api") and hasattr(winos.WinOS, "api") and hasattr(lxos.LxOS, "setopt_tv"))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "true"
            lxsb.build_true(str(p))
            b = p.read_bytes()
        self.assertEqual(b[:4], b"\x7fELF")
        self.assertEqual(struct.unpack_from("<HH", b, 16), (2, 0x3E))          # ET_EXEC, x86-64
        self.assertIn(b"\x0f\x05", b)                                          # syscall


if __name__ == "__main__":
    unittest.main()
