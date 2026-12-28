# -*- coding: utf-8 -*-
"""The Linux x86-64 runtime is assembled on any OS (nothing is run, no port is opened) and its ELF is checked statically:
no Windows import call is left, every exit label (with 12 = lib_install) ends in exit_group, no segment is both writable and executable, and the bss covers the buffer."""
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bled import selftest  # noqa: E402
from bled.chain import chain as C  # noqa: E402
from bled.runtime import control  # noqa: E402
from bled.seal import seal as S  # noqa: E402

CONFIGS = {
    'plain': dict(),
    'full': dict(sb=15, ll_adapt=True),
    'strict': dict(sb=15, ll_strict=True, ll_adapt=True),
    'attacks_segv': dict(sb=15, attacks=True, segv=True),
}
PT_LOAD, PT_GNU_STACK = 1, 0x6474E551
PF_X, PF_W = 1, 2


def phdrs(b):
    phoff, = struct.unpack_from('<Q', b, 32)
    phentsize, phnum = struct.unpack_from('<HH', b, 54)
    return [struct.unpack_from('<IIQQQQQQ', b, phoff + i * phentsize) for i in range(phnum)]


def _fresh_rtnet():
    import importlib
    from bled.runtime import manifest as MS
    MS._M = None
    from bled.runtime import rtnet
    return importlib.reload(rtnet)


def wx_ok(b):
    return all(not (fl & PF_W and fl & PF_X) for _t, fl, *_r in phdrs(b))


class LinuxBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = Path(tempfile.mkdtemp())
        cls.old = {k: os.environ.get(k) for k in ('BLED_HOME', 'BLED_MANIFEST')}
        os.environ['BLED_HOME'] = str(cls.td / 'home')
        from bled.lib import build as LB
        ctx = C.Ctx()
        lib, _n = LB.build()
        store = cls.td / 'store'
        C.build_store(selftest._items(), store, ctx, lib, whole_cmd=selftest._figs(cls.td))
        S.gen_keypair(cls.td / 'k', cls.td / 'k')
        assert S.sign_store(store, 1, 1, cls.td / 'k' / 'seal.priv', ctx=ctx)['ok']
        cls.trust = control.make_trust(cls.td / 'trust', (cls.td / 'k' / 'seal.pub').read_bytes(), 1)
        mf = cls.td / 'manifest.json'
        import json
        mf.write_text(json.dumps(dict(lib=str(store / 'lib.blex'), seal=str(store / 'SEAL.bin'), bundle=str(store / 'BUNDLE.bin'), headers={})), encoding='utf-8')
        os.environ['BLED_MANIFEST'] = str(mf)
        cls.rtnet = _fresh_rtnet()                # rtnet reads the manifest when it is imported: read it again with this one
        rtnet = cls.rtnet
        cls.built = {}
        for name, kw in CONFIGS.items():
            n = rtnet.make_rt('linux')(dbname=b'bled', dbport=6475, dbuser=b'bled_port', trust_dir=str(cls.trust), hostcheck=True, **kw)
            img = n.build()
            exe, info = img.build()
            cls.built[name] = (n, exe, info)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)
        for k, v in cls.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _fresh_rtnet()

    def test_elf_header(self):
        for name, (_n, exe, _i) in self.built.items():
            self.assertEqual(exe[:4], b'\x7fELF', name)
            self.assertEqual(struct.unpack_from('<HH', exe, 16), (2, 0x3E), name)

    def test_no_windows_import_call_left(self):
        """Every self.api(...) found a Linux mouth (an unknown name raises NotImplementedError at build), and no IAT call is emitted."""
        for name, (n, _exe, _i) in self.built.items():
            self.assertEqual(n.imports(), {}, name)
            self.assertEqual([t for _s, _l, t in n.a.trace if t.startswith('call_iat')], [], name)

    def test_die_codes_include_12_and_end_in_exit_group(self):
        from bled.runtime import lxos
        self.assertIn(12, lxos.LxOS.DIE_CODES)
        for name, (n, exe, info) in self.built.items():
            for code in lxos.LxOS.DIE_CODES:
                self.assertIn('die%d' % code, n.a.labels, (name, code))
            off = info['text_rva'] + n.a.labels['die']          # file offset = rva (the header page is mapped at the image base)
            tail = exe[off:off + 16]
            self.assertIn(b'\xb8\xe7\x00\x00\x00\x0f\x05', tail, name)     # mov eax, 231 (exit_group); syscall
        # the sandbox exits jump to 'die' with codes from the one table, which is apart from the seal codes and the die codes
        self.assertEqual(set(lxos.LxOS.DIE_CODES) & set(control.SANDBOX_CODES), set())
        self.assertEqual(set(lxos.LxOS.DIE_CODES) & set(control.SEAL_CODES), set())

    def test_w_xor_x(self):
        for name, (_n, exe, _i) in self.built.items():
            self.assertTrue(wx_ok(exe), name)
            stack = [ph for ph in phdrs(exe) if ph[0] == PT_GNU_STACK]
            self.assertEqual(len(stack), 1, name)
            self.assertFalse(stack[0][1] & PF_X, name)

    def test_w_xor_x_check_catches_the_seeded_fault(self):
        from bled.runtime import elf
        n, _exe, _i = self.built['plain']
        elf.ElfImage.wx_bug = True
        try:
            exe, _ = elf.ElfImage(n.a, n.d.b, n.d.labels).build()
        finally:
            elf.ElfImage.wx_bug = False
        self.assertFalse(wx_ok(exe))

    def test_bss_covers_the_buffer(self):
        from bled.runtime import elf
        for name, (_n, exe, info) in self.built.items():
            loads = [ph for ph in phdrs(exe) if ph[0] == PT_LOAD]
            self.assertEqual(len(loads), 2, name)
            _t, fl, off, vaddr, _p, filesz, memsz, _al = loads[1]
            self.assertEqual(fl & PF_X, 0, name)
            self.assertEqual(info['buf_size'], elf.ElfImage.BUFSZ, name)
            self.assertEqual(vaddr - info['image_base'], info['data_rva'], name)
            self.assertGreaterEqual(filesz, info['data_bytes'], name)
            self.assertGreaterEqual(vaddr + memsz, info['image_base'] + info['buf_rva'] + info['buf_size'], name)
            self.assertEqual(off + filesz, len(exe), name)

    def test_bss_holds_every_buffer_offset_the_code_uses(self):
        """The code addresses BUF up to rtev.BUFTOT (slots, poll list, ...): the ELF's bss must be at least that large (11-30: it was 4 MiB and the poll list at BUF+0x610008 faulted)."""
        from bled.runtime import rtev
        for name, (_n, _exe, info) in self.built.items():
            self.assertGreaterEqual(info['buf_size'], rtev.BUFTOT, name)


if __name__ == '__main__':
    unittest.main()
