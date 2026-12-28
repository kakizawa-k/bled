# -*- coding: utf-8 -*-
"""osplat (the one place for the tool side's OS differences): on Windows it gives the values the tools used before; naming Linux gives the Linux values.
Static only: no process is started, no port is opened."""
import platform
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bled.runtime import control, osplat  # noqa: E402

W = osplat.Plat('windows')
L = osplat.Plat('linux')


class OsPlat(unittest.TestCase):
    def test_windows_values_are_the_old_ones(self):
        self.assertEqual(W.exe('bled_rt_x'), 'bled_rt_x.exe')
        self.assertEqual(W.norm('A/Bin'), 'a\\bin')
        self.assertEqual(W.parent_muts(['killjob', 'x']), ['killjob', 'x'])
        self.assertEqual(W.rt_mixins, ())
        from bled.runtime import x64
        self.assertIs(W.image, x64.Image)
        self.assertEqual(W.target, 'windows')
        self.assertEqual(W.exit_codes, dict(seal=(31, 33, 34, 35, 36), sandbox=()))
        self.assertEqual(W.detach_kw(), dict(creationflags=0x00000008 | 0x00000200 | 0x08000000))
        self.assertTrue(W.supported(machine='AMD64', bits64=True))
        self.assertFalse(W.supported(machine='ARM64', bits64=True))
        self.assertFalse(W.supported(machine='AMD64', bits64=False))

    def test_linux_values(self):
        self.assertEqual(L.exe('bled_rt_x'), 'bled_rt_x')
        self.assertEqual(L.norm('/a/Bin'), '/a/Bin')
        self.assertEqual(L.parent_muts(['killjob', 'x']), ['killpar', 'x'])        # the Linux parent knows PR_SET_PDEATHSIG as killpar
        self.assertEqual([c.__name__ for c in L.rt_mixins], ['LxEv', 'LxSandbox', 'LxOS'])
        from bled.runtime import elf
        self.assertIs(L.image, elf.ElfImage)
        self.assertEqual(L.target, 'linux')
        self.assertEqual(L.exit_codes, dict(seal=(31, 33, 34, 35, 36), sandbox=(41, 42, 43, 44, 45, 46, 47)))
        self.assertNotIn('creationflags', L.detach_kw())
        # Linux is in RUNNABLE (the self-test item (h) and the sealed-executable tests run on it): x86-64 and a 64-bit Python only
        self.assertTrue(L.supported(machine='x86_64', bits64=True))
        self.assertFalse(L.supported(machine='aarch64', bits64=True))
        self.assertFalse(L.supported(machine='x86_64', bits64=False))

    def test_parent_of_each_os(self):
        """Windows keeps rtparent (Job Object); Linux gets lxparent, and launcher's killjob reaches it as killpar (PR_SET_PDEATHSIG)."""
        import struct
        import tempfile
        from bled.runtime import lxparent, rtparent
        self.assertIs(W.parent, rtparent)
        self.assertIs(L.parent, lxparent)
        par = lxparent.Parent('./bled_rt', workers=8, port=1, mut=L.parent_muts(['killjob']))
        self.assertTrue(par.pdeath)
        self.assertFalse(lxparent.Parent('./bled_rt', mut=L.parent_muts([])).pdeath)
        with self.assertRaises(AssertionError):
            lxparent.Parent('./bled_rt', mut=W.parent_muts(['killjob']))        # the Windows name is unknown to the Linux parent
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'bled_parent'
            lxparent.build_parent(str(p), './bled_rt', workers=8, port=1, mut=L.parent_muts(['killjob']))
            b = p.read_bytes()
        self.assertEqual(b[:4], b'ELF')
        self.assertEqual(struct.unpack_from('<HH', b, 16), (2, 0x3E))

    def test_one_table_for_exit_codes(self):
        from bled.runtime import lxsb
        self.assertIs(control.SEAL_CODES, osplat.SEAL_CODES)
        self.assertIs(control.SANDBOX_CODES, osplat.SANDBOX_CODES)
        self.assertIs(lxsb.SANDBOX_CODES, osplat.SANDBOX_CODES)
        self.assertEqual(set(osplat.SEAL_CODES) & set(osplat.SANDBOX_CODES), set())

    def test_this_machine_matches_the_old_rule(self):
        old = sys.maxsize > 2 ** 32 and platform.machine().lower() in ('amd64', 'x86_64') and sys.platform in ('win32', 'linux')
        self.assertEqual(control.supported(), old)
        self.assertEqual(osplat.P.name == 'windows', sys.platform == 'win32')

    def test_make_rt_takes_the_mixins_from_osplat(self):
        from bled.runtime import rtnet
        self.assertIs(rtnet.make_rt('windows'), rtnet.RT)
        lx = rtnet.make_rt('linux')
        self.assertEqual(lx.__mro__[1:4], L.rt_mixins)
        self.assertIs(lx.IMAGE, L.image)
        with self.assertRaises(ValueError):
            rtnet.make_rt('mac')

    def test_no_os_branch_left_in_the_callers(self):
        """os.name / PowerShell / tasklist / taskkill are only in osplat.py among the runtime's tool files."""
        files = ['bled/runtime/control.py', 'bled/runtime/launcher.py', 'bled/runtime/proc.py', 'bled/cli.py', 'bled/devup.py', 'bled/doctor.py',
                 'bled/selftest.py', 'bled/runtime/rtnet.py', 'bled/runtime/rt.py', 'bled/wasm_entry/selftest.py']
        pat = re.compile(r'os\.name|powershell|tasklist|taskkill', re.I)
        hits = ['%s:%d' % (f, i) for f in files for i, ln in enumerate((ROOT / f).read_text(encoding='utf-8').splitlines(), 1) if pat.search(ln)]
        self.assertEqual(hits, [])


if __name__ == '__main__':
    unittest.main()
