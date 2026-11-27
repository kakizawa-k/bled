# x64y.py -- x64x.py に、Ed25519 (多倍長の整数・SHA-512) で足りなかった命令の符号化を足す。opcode は自分の知識で書いた (compiler・assembler・library は通らない)。元の x64.py・x64x.py は直さない。
import struct

from bled.runtime.x64x import *
from bled.runtime.x64x import Asm, Mem, RIP, M, CC

from bled.runtime import x64 as _x64
_x64._ALUN.update({2: 'adc', 3: 'sbb'})      # trace の名前表 (元の表は ADC・SBB を知らない)
_x64._SHN.update({2: 'rcl', 3: 'rcr'})
ADC, SBB = 2, 3          # ALU の番号 (alu_rr / alu_rm / alu_mr / alu_ri にそのまま渡せる: opcode = 番号*8+1 / +3・83 /番号)
RCL, RCR = 2, 3          # 回す命令の /digit


def _mul_r(self, src, w=1):                       # F7 /4  (rdx:rax = rax * r/m)
    self._inst(b'\xF7', 4, src, w)


def _imul_rri(self, dst, src, imm, w=1):          # 6B /r ib  (dst = src * imm8・下位だけ)
    self._inst(b'\x6B', dst, src, w, struct.pack('<b', imm))


def _shift1(self, kind, dst, w=1):                # D1 /kind  (1 桁だけ。CF を通す shl / rcl に使う)
    self._inst(b'\xD1', kind, dst, w)


def _dec_r(self, dst, w=1):                       # FF /1  (CF を壊さない)
    self._inst(b'\xFF', 1, dst, w)


def _call_r(self, reg):                           # FF /2
    self._inst(b'\xFF', 2, reg, 0)


def _raw(self, bs):
    self.b += bs
    self.ninstr += 1


def _std(self):
    _raw(self, b'\xFD')


def _cld(self):
    _raw(self, b'\xFC')


def _clc(self):
    _raw(self, bytes([0xF8]))


def _rep_movsq(self):                             # F3 REX.W A5
    _raw(self, b'\xF3\x48\xA5')


def _rep_stosq(self):                             # F3 REX.W AB
    _raw(self, b'\xF3\x48\xAB')


for _n, _f in [('mul_r', _mul_r), ('imul_rri', _imul_rri), ('shift1', _shift1), ('dec_r', _dec_r), ('call_r', _call_r),
               ('std', _std), ('clc', _clc), ('cld', _cld), ('rep_movsq', _rep_movsq), ('rep_stosq', _rep_stosq)]:
    setattr(Asm, _n, _f)
