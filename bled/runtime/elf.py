# -*- coding: utf-8 -*-
"""Build a static Linux x86-64 ELF image with the same interface as x64.Image."""
import struct


# ---------------------------------------------------------------- ELF64 (Linux x86-64・静的・libc なし) を bytes で組む
# (Windows の x64.Image (PE32+) と並ぶ。この ElfImage は、同じ口 (asm, data, data_labels, imports, entry) と同じ build() の戻りを持つ)
IMAGE_BASE = 0x400000
PAGE = 0x1000


def _al(x, a):
    return (x + a - 1) // a * a


class ElfImage:
    """1 つの実行 file (ET_EXEC・PT_LOAD 2 つ)。
    segment 1 (R+X): ELF header + program header + .text。 segment 2 (R+W): .data (初期化) + .buf (未初期化 = bss)。
    W と X が同じ segment に同居しない。PT_GNU_STACK (RW・実行不可) を付ける。"""
    BUFSZ = 0x400000
    SUBSYS = 0              # (Windows 版の名残・使わない)
    wx_bug = False          # 試験用の誤り: text を W+X にする (W^X の検査が落とす)
    bss_short = 0           # 試験用の誤り: bss の大きさを減らす

    def __init__(self, asm, data, data_labels, imports=None, entry='entry'):
        self.asm, self.data, self.data_labels = asm, bytes(data), data_labels
        self.entry = entry

    def build(self):
        asm = self.asm
        code = bytes(asm.b)
        text_off = PAGE                                  # file の中・vaddr の中とも、先頭の 1 page は header
        text_rva = text_off
        data_rva = _al(text_rva + len(code), PAGE)
        data_off = _al(text_off + len(code), PAGE)
        buf_rva = data_rva + _al(len(self.data), PAGE)
        bufsz = self.BUFSZ - ElfImage.bss_short
        sym = {}
        for k, v in asm.labels.items():
            sym[k] = text_rva + v
        for k, v in self.data_labels.items():
            sym[k] = data_rva + v
        sym['BUF'] = buf_rva
        sym['BUFEND'] = buf_rva + bufsz
        out = bytearray(code)
        for pos, name, end, extra in asm.fix:
            tgt = sym[name]
            rel = tgt - (text_rva + end) if extra == 'rel32' else tgt + extra - (text_rva + end)
            struct.pack_into('<i', out, pos, rel)
        code = bytes(out)
        entry = IMAGE_BASE + sym[self.entry]
        ehdr = struct.pack('<16sHHIQQQIHHHHHH', b'\x7fELF\x02\x01\x01\x00' + bytes(8), 2, 0x3E, 1, entry, 64, 0, 0, 64, 56, 3, 64, 0, 0)
        PF_X, PF_W, PF_R = 1, 2, 4
        tflags = PF_R | PF_X | (PF_W if ElfImage.wx_bug else 0)
        ph1 = struct.pack('<IIQQQQQQ', 1, tflags, 0, IMAGE_BASE, IMAGE_BASE, text_off + len(code), text_off + len(code), PAGE)
        memsz2 = (buf_rva - data_rva) + bufsz
        ph2 = struct.pack('<IIQQQQQQ', 1, PF_R | PF_W, data_off, IMAGE_BASE + data_rva, IMAGE_BASE + data_rva, len(self.data), memsz2, PAGE)
        ph3 = struct.pack('<IIQQQQQQ', 0x6474E551, PF_R | PF_W, 0, 0, 0, 0, 0, 16)          # PT_GNU_STACK
        hdr = ehdr + ph1 + ph2 + ph3
        assert len(hdr) <= PAGE
        exe = bytearray(hdr + bytes(PAGE - len(hdr)))
        exe += code
        exe += bytes(data_off - len(exe))
        exe += self.data
        info = dict(code_bytes=len(code), instr=asm.ninstr, exe_bytes=len(exe), text_rva=text_rva, buf_rva=buf_rva, buf_size=bufsz,
                    data_rva=data_rva, image_base=IMAGE_BASE, entry_rva=sym[self.entry], data_bytes=len(self.data), idata_bytes=0)
        return bytes(exe), info
