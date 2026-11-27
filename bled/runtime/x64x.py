# x64x.py -- native\x64.py (写し) に、この試験で足りなかった命令の符号化を足す。opcode は自分の知識で書いた (compiler・assembler・library は通らない)。
import struct

from bled.runtime.x64 import *
from bled.runtime.x64 import Asm, Mem, RIP, M, Image, CC


def _byte_reg_needs_rex(r):
    return 4 <= r <= 7        # spl bpl sil dil (REX が無いと ah ch dh bh になる)


def _movzx_rm16(self, dst, mem):          # 0F B7 /r
    self._inst(b'\x0F\xB7', dst, mem, 0)


def _movsx_rm8(self, dst, mem, w=0):      # 0F BE /r
    self._inst(b'\x0F\xBE', dst, mem, w)


def _movzx_rr8(self, dst, src):           # 0F B6 /r (r/m = レジスタ)
    self._inst(b'\x0F\xB6', dst, src, 0, force_rex=_byte_reg_needs_rex(src))


def _mov_mr16(self, mem, src):            # 66 89 /r
    self._inst(b'\x89', src, mem, 0, pfx=b'\x66')


def _mov_mr8x(self, mem, src):            # 88 /r (どの register でも)
    self._inst(b'\x88', src, mem, 0, force_rex=_byte_reg_needs_rex(src))


def _alu_mi8(self, op, mem, imm):         # 80 /op ib  (byte の memory と即値)
    self._inst(b'\x80', op, mem, 0, struct.pack('<B', imm & 255))


def _alu_mi16(self, op, mem, imm):        # 66 83 /op ib  (word の memory と符号拡張の imm8)
    assert -128 <= imm <= 127
    self._inst(b'\x83', op, mem, 0, struct.pack('<b', imm), pfx=b'\x66')


def _imul_rr(self, dst, src, w=0):        # 0F AF /r
    self._inst(b'\x0F\xAF', dst, src, w)


def _div_r(self, src, w=0):               # F7 /6
    self._inst(b'\xF7', 6, src, w)


def _neg_r(self, dst, w=0):               # F7 /3
    self._inst(b'\xF7', 3, dst, w)


def _shift_cl(self, kind, dst, w=0):      # D3 /kind  (dst = register か Mem。回す桁は cl)
    self._inst(b'\xD3', kind, dst, w)


def _test_ri(self, dst, imm, w=0):        # F7 /0 id
    self._inst(b'\xF7', 0, dst, w, struct.pack('<I', imm & 0xFFFFFFFF))


def _setcc(self, cc, dst):                # 0F 90+cc /0
    self._inst(bytes([0x0F, 0x90 + CC[cc]]), 0, dst, 0, force_rex=_byte_reg_needs_rex(dst) if isinstance(dst, int) else False)


def _cmov(self, cc, dst, src, w=0):       # 0F 40+cc /r
    self._inst(bytes([0x0F, 0x40 + CC[cc]]), dst, src, w)


def _jmp_r(self, reg):                    # FF /4
    self._inst(b'\xFF', 4, reg, 0)


def _movsxd(self, dst, src):              # REX.W 63 /r
    self._inst(b'\x63', dst, src, 1)


def _rep_movsb(self):                     # F3 A4
    self.b += b'\xF3\xA4'
    self.ninstr += 1


def _rep_stosd(self):                     # F3 AB
    self.b += b'\xF3\xAB'
    self.ninstr += 1


def _dd_rel(self, target, base):          # 命令ではない。4 byte の「target - base」 (飛び表用。組み上がった後に埋める)
    pos = len(self.b)
    self.b += struct.pack('<i', 0)
    self.fix2.append((pos, target, base))


def _resolve_dd(self):
    for pos, t, b in self.fix2:
        struct.pack_into('<i', self.b, pos, self.labels[t] - self.labels[b])


def _align(self, n):
    while len(self.b) % n:
        self.b.append(0xCC)


def _int3(self):
    self.b.append(0xCC)
    self.ninstr += 1


def _alu_ri_m32(self, op, mem, imm):      # 32 bit の memory と即値
    self.alu_ri(op, mem, imm, 0)


for _n, _f in [('movzx_rm16', _movzx_rm16), ('movsx_rm8', _movsx_rm8), ('movzx_rr8', _movzx_rr8), ('mov_mr16', _mov_mr16),
               ('mov_mr8x', _mov_mr8x), ('alu_mi8', _alu_mi8), ('alu_mi16', _alu_mi16), ('imul_rr', _imul_rr), ('div_r', _div_r),
               ('neg_r', _neg_r), ('shift_cl', _shift_cl), ('test_ri', _test_ri), ('setcc', _setcc), ('cmov', _cmov),
               ('jmp_r', _jmp_r), ('movsxd', _movsxd), ('rep_movsb', _rep_movsb), ('rep_stosd', _rep_stosd),
               ('dd_rel', _dd_rel), ('resolve_dd', _resolve_dd), ('align', _align), ('int3', _int3)]:
    setattr(Asm, _n, _f)

_old_init = Asm.__init__


def _init(self):
    _old_init(self)
    self.fix2 = []


Asm.__init__ = _init
