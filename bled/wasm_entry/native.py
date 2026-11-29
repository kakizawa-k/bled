"""Optimizing compiler from a verified unit to x86-64 machine code, and a runner.

Uses a lazy virtual operand stack, up to 8 callee-saved local registers (loop-weighted),
compact per-procedure local frames, dual-entry register calling convention for direct
calls, compare+branch fusion, address/LEA folding, static-global and same-base bounds-check
elimination, and baseline x86-64 + SSE2 instructions only. Stop codes match the reference
VM, plus 111 for value stack overflow and 118 for balance-check failure.

Context block (rbp): +0 memory bytes, +8 saved rsp, +16 depth, +20 depth limit,
+24 pages, +32 page limit, +40 stop code set by a port, +48 memory base,
+56 final value stack pointer, +64 last procedure entered, +80 remaining fuel
(counted at procedure entry and at backward jumps), +88 value stack limit,
+96 and +104 scratch for the port call.
"""
import bisect
import ctypes
import hashlib
import hmac
import mmap
import os
import platform
import struct

from . import _base as B
from . import core

TEMPLATE_VERSION = 28
M32 = 0xFFFFFFFF
M64 = (1 << 64) - 1
FRAME = 2048
OFF_OPS = 0x400
OFF_FR = 0x800
RAX, RCX, RDX, RBX, RSP, RBP, RSI, RDI = 0, 1, 2, 3, 4, 5, 6, 7
R8, R9, R10, R11, R12, R13, R14, R15 = 8, 9, 10, 11, 12, 13, 14, 15
SCRATCH = (RAX, RCX, RDX, R11)
SCRATCH_3 = (RAX, RCX, RDX)
ARG_REGS = (RAX, RCX, RDX, R11)
LOC_REGS_7 = (R12, R13, R14, R15, R8, R9, R10)
LOC_REGS_8 = (R12, R13, R14, R15, R8, R9, R10, RSI)
LOC_REGS_LEAF9 = (R11, R12, R13, R14, R15, R8, R9, R10, RSI)
LOC_REGS_LEAF8 = (R11, R12, R13, R14, R15, R8, R9, R10)
HOST_VOL = (R8, R9, R10)
WRAP_LEN = {
    (0, 0): 0, (1, 0): 7, (2, 0): 11, (3, 0): 15, (4, 0): 19,
    (0, 1): 13, (1, 1): 20, (2, 1): 24, (3, 1): 28, (4, 1): 32,
}

CC = dict(b=2, ae=3, e=4, ne=5, be=6, a=7, s=8, p=10, np=11, l=12, ge=13, le=14, g=15)
CC_INV = dict(b="ae", ae="b", e="ne", ne="e", be="a", a="be", l="ge", ge="l", le="g", g="le")
CC_SWAP = dict(b="a", a="b", be="ae", ae="be", e="e", ne="ne", l="g", g="l", le="ge", ge="le")

POP_A, POP_C, POP_D = "48 83 EF 08 48 8B 07", "48 83 EF 08 48 8B 0F", "48 83 EF 08 48 8B 17"
PUSH_A = "48 89 07 48 83 C7 08"
X0A, X1C, AX0 = "66 48 0F 6E C0", "66 48 0F 6E C9", "66 48 0F 7E C0"
S0A, S1C, AS0 = "66 0F 6E C0", "66 0F 6E C9", "66 0F 7E C0"
SETB = "0F B6 C0"
FUEL = "48 83 6D 50 01"
POPCNT = ("48 89 C1 48 D1 E9 48 BA 55 55 55 55 55 55 55 55 48 21 D1 48 29 C8 48 89 C1 48 C1 E9 02 48 BA 33 33 33 33 33 33 33 33 48 21 D0 48 21 D1 48 01 C8 "
          "48 89 C1 48 C1 E9 04 48 01 C8 48 BA 0F 0F 0F 0F 0F 0F 0F 0F 48 21 D0 48 BA 01 01 01 01 01 01 01 01 48 0F AF C2 48 C1 E8 38")
BIN = {"ADD": "01 C8", "SUB": "29 C8", "MUL": "0F AF C1", "AND": "48 21 C8", "OR": "48 09 C8", "XOR": "48 31 C8", "SHL": "D3 E0", "SHRU": "D3 E8",
       "SHRS": "D3 F8", "ROTR": "D3 C8", "EQ": "48 39 C8 0F 94 C0 " + SETB, "LTU": "48 39 C8 0F 92 C0 " + SETB,
       "ADD64": "48 01 C8", "SUB64": "48 29 C8", "MUL64": "48 0F AF C1", "SHL64": "48 D3 E0", "SHRU64": "48 D3 E8", "SHRS64": "48 D3 F8",
       "ROTR64": "48 D3 C8", "ROTL64": "48 D3 C0"}
UN = {"EQZ": "48 85 C0 0F 94 C0 " + SETB, "WRAP": "89 C0", "EXTU": "89 C0", "EXTS": "48 63 C0", "EXT8S64": "48 0F BE C0", "EXT16S64": "48 0F BF C0",
      "POPCNT": POPCNT, "POPCNT64": POPCNT}
NOP = ("CAST_F32", "CAST_F64", "BITS_F32", "BITS_F64")
FARITH = {"ADD": "58", "SUB": "5C", "MUL": "59", "DIV": "5E"}
FROUND = ("NEAREST", "FLOOR", "CEIL", "TRUNC")
FCMP = {"EQ": ("C1", "0F 94 C0 0F 9B C1 20 C8"), "NE": ("C1", "0F 95 C0 0F 9A C1 08 C8"), "LT": ("C8", "0F 97 C0"), "GT": ("C1", "0F 97 C0"),
        "LE": ("C8", "0F 93 C0"), "GE": ("C1", "0F 93 C0")}
LD = {"LD8": (1, "0F B6 04 03"), "LD32": (4, "8B 04 03"), "LD64": (8, "48 8B 04 03")}
ST = {"ST8": (1, "88 0C 03"), "ST32": (4, "89 0C 03"), "ST64": (8, "48 89 0C 03")}
TRAPS = (101, 102, 105, 106, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119)
PLAIN = ("JTAB", "LGET", "LSET", "PUSH", "PUSH64", "DROP", "DUP", "SWAP", "JMP", "JZ", "JNZ", "PROC", "PRET", "PCALL", "CALLI", "HOST", "DIVU", "REMU", "DIVS", "REMS",
         "DIVS64", "REMS64", "CLZ", "CTZ", "CLZ64", "CTZ64", "MSIZE", "MGROW", "FILL", "MOVE", "TRAP", "RESP")

K32, K64 = 0x80000000, 1 << 63
ALU_RR_OP = {"ADD": 0x01, "SUB": 0x29, "AND": 0x21, "OR": 0x09, "XOR": 0x31, "CMP": 0x39, "TEST": 0x85}
ALU_RI_EXT = {"ADD": 0, "OR": 1, "AND": 4, "SUB": 5, "XOR": 6, "CMP": 7}
SHIFT_EXT = {"ROTL": 0, "ROTR": 1, "SHL": 4, "SHRU": 5, "SHRS": 7}
LAST_FLUSH = []
QUIET64 = "48 0F BA E8 33"      # set bit 51 of rax
QUIET32 = "0D 00 00 40 00"      # set bit 22 of eax


def d2b(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def s32(v):
    v &= M32
    return v - 0x100000000 if v >= 0x80000000 else v


def s64(v):
    v &= M64
    return v - (1 << 64) if v >= (1 << 63) else v


def fits_i8(v):
    return -128 <= v <= 127


def fits_i32(v):
    return -0x80000000 <= v <= 0x7FFFFFFF


def abi_name():
    if platform.machine().lower() not in ("amd64", "x86_64"):
        return None
    if os.name == "nt":
        return "win64"
    if os.name == "posix" and platform.system() == "Linux":
        return "sysv"
    return None


def supported():
    return abi_name() is not None


def has_template(name):
    return name in BIN or name in UN or name in NOP or name in LD or name in ST or name in B.FLOAT_OPS or name in PLAIN


class Asm(object):
    def __init__(self):
        self.b = bytearray()
        self.fix = []
        self.fix8 = []
        self.fbr = []
        self.dead = []
        self.lab = {}
        self.rel = []
        self.tabs = []
        self.n = 0
        self.flush_pcs, self.drop_at, self.cur_pc = [], None, 0

    def raw(self, hx):
        self.b += bytes.fromhex(hx)

    def tab32(self, base, name):
        self.tabs.append((len(self.b), name, base))
        self.b += bytes(4)

    def i32(self, v):
        self.b += struct.pack("<I", v & M32)

    def i64(self, v):
        self.b += struct.pack("<Q", v & M64)

    def reloc(self, kind):
        self.rel.append((len(self.b), kind))
        self.b += bytes(8)

    def label(self, name):
        self.lab[name] = len(self.b)

    def new(self):
        self.n += 1
        return ("L", self.n)

    def _rel32(self, name):
        self.fix.append((len(self.b), name))
        self.b += bytes(4)

    def jmp(self, name):
        if name in self.lab:
            rel = self.lab[name] - (len(self.b) + 2)
            if -128 <= rel <= 127:
                self.b.append(0xEB)
                self.fix8.append((len(self.b), name))
                self.b.append(rel & 0xFF)
                return
        else:
            self.fbr.append((len(self.b), True, 0, name))
        self.b.append(0xE9)
        self._rel32(name)

    def jcc(self, cc, name):
        code = CC[cc]
        if name in self.lab:
            rel = self.lab[name] - (len(self.b) + 2)
            if -128 <= rel <= 127:
                self.b.append(0x70 | code)
                self.fix8.append((len(self.b), name))
                self.b.append(rel & 0xFF)
                return
        else:
            self.fbr.append((len(self.b), False, code, name))
        self.b += bytes([0x0F, 0x80 | code])
        self._rel32(name)

    def call(self, name):
        self.b.append(0xE8)
        self._rel32(name)

    def finish(self):
        # 2-pass forward short-branch relaxation (rel32 -> rel8) + dead-range compaction
        lab = self.lab
        dead_spans = sorted(self.dead)
        dead_starts = [d0 for d0, _d1 in dead_spans]
        def in_dead(p):
            idx = bisect.bisect_right(dead_starts, p) - 1
            return idx >= 0 and p < dead_spans[idx][1]
        shrunk = []
        shrunk_fix_pos = set()
        for pos, is_jmp, code, name in self.fbr:
            if dead_spans and in_dead(pos):
                continue
            orig_len = 5 if is_jmp else 6
            dist = lab[name] - (pos + orig_len)
            if 0 <= dist <= 127:
                shrunk.append((pos, orig_len, is_jmp, code, name))
                shrunk_fix_pos.add(pos + (1 if is_jmp else 2))
        if shrunk or dead_spans:
            # Merge shrunk branches and dead spans in ascending byte order
            edits = []
            for pos, orig_len, is_jmp, code, name in shrunk:
                edits.append((pos, pos + orig_len, bytes([0xEB if is_jmp else (0x70 | code), 0]), name))
            for d0, d1 in dead_spans:
                edits.append((d0, d1, b"", None))
            edits.sort(key=lambda x: x[0])
            cuts = []
            cum = [0]
            tot = 0
            for e0, e1, repl, _nm in edits:
                cuts.append(e0 + len(repl))
                tot += (e1 - e0) - len(repl)
                cum.append(tot)
            def shift(x):
                return cum[bisect.bisect_right(cuts, x)]
            chunks = []
            prev = 0
            b = self.b
            new_fix8 = [(p - shift(p), nm) for p, nm in self.fix8 if not (dead_spans and in_dead(p))]
            for e0, e1, repl, name in edits:
                if e0 > prev:
                    chunks.append(b[prev:e0])
                if repl:
                    chunks.append(repl)
                    new_fix8.append((e0 + 1 - shift(e0 + 1), name))
                prev = e1
            if prev < len(b):
                chunks.append(b[prev:])
            out = bytearray(b"".join(chunks))
            for k in lab:
                lab[k] -= shift(lab[k])
            self.rel = [(p - shift(p), kind) for p, kind in self.rel if not (dead_spans and in_dead(p))]
            for pos, name in self.fix:
                if pos not in shrunk_fix_pos and not (dead_spans and in_dead(pos)):
                    np = pos - shift(pos)
                    struct.pack_into("<i", out, np, lab[name] - (np + 4))
            for np, name in new_fix8:
                struct.pack_into("<b", out, np, lab[name] - (np + 1))
            for pos, name, base in self.tabs:
                np = pos - shift(pos)
                nb = base - shift(base)
                struct.pack_into("<i", out, np, lab[name] - nb)
            self.b = out
            return bytes(out)
        for pos, name in self.fix:
            struct.pack_into("<i", self.b, pos, lab[name] - (pos + 4))
        for pos, name in self.fix8:
            struct.pack_into("<b", self.b, pos, lab[name] - (pos + 1))
        for pos, name, base in self.tabs:
            struct.pack_into("<i", self.b, pos, lab[name] - base)
        return bytes(self.b)

    # -------- x86-64 low-level emitters --------
    def _rex(self, w, r, x, b, force=False):
        v = (w << 3) | ((r >> 3) << 2) | ((x >> 3) << 1) | (b >> 3)
        if v or force:
            self.b.append(0x40 | v)

    def _mem(self, w, opb, reg, base, disp=0, force_rex=False):
        self._rex(w, reg, 0, base, force_rex)
        self.b += opb
        b7 = base & 7
        if disp == 0 and b7 != 5:
            mod, db = 0, b""
        elif -128 <= disp <= 127:
            mod, db = 1, struct.pack("<b", disp)
        else:
            mod, db = 2, struct.pack("<i", disp)
        self.b.append((mod << 6) | ((reg & 7) << 3) | b7)
        if b7 == 4:
            self.b.append(0x24)
        self.b += db

    def _sib(self, w, opb, reg, base, idx, scale=1, disp=0, force_rex=False):
        sc = 0 if scale == 1 else (1 if scale == 2 else (2 if scale == 4 else 3))
        self._rex(w, reg, idx, base, force_rex)
        self.b += opb
        b7 = base & 7
        if disp == 0 and b7 != 5:
            mod, db = 0, b""
        elif -128 <= disp <= 127:
            mod, db = 1, struct.pack("<b", disp)
        else:
            mod, db = 2, struct.pack("<i", disp)
        self.b.append((mod << 6) | ((reg & 7) << 3) | 4)
        self.b.append((sc << 6) | ((idx & 7) << 3) | b7)
        self.b += db

    def push_r(self, r):
        if r >= 8:
            self.b.append(0x41)
        self.b.append(0x50 + (r & 7))

    def pop_r(self, r):
        if r >= 8:
            self.b.append(0x41)
        self.b.append(0x58 + (r & 7))

    def mov_rr(self, w, dst, src):
        if dst == src and w:
            return
        self._rex(w, src, 0, dst)
        self.b += bytes([0x89, 0xC0 | ((src & 7) << 3) | (dst & 7)])

    def mov_ri(self, dst, val, is64=False):
        val &= M64 if is64 else M32
        if val == 0:
            self._rex(0, dst, 0, dst)
            self.b += bytes([0x31, 0xC0 | ((dst & 7) << 3) | (dst & 7)])
        elif val <= M32:
            if dst >= 8:
                self.b.append(0x41)
            self.b.append(0xB8 + (dst & 7))
            self.b += struct.pack("<I", val)
        elif is64 and fits_i32(s64(val)):
            self._rex(1, 0, 0, dst)
            self.b += bytes([0xC7, 0xC0 | (dst & 7)]) + struct.pack("<i", s64(val))
        else:
            self._rex(1, 0, 0, dst)
            self.b.append(0xB8 + (dst & 7))
            self.b += struct.pack("<Q", val)

    def alu_rr(self, w, op, dst, src):
        if op == "MUL":
            self._rex(w, dst, 0, src)
            self.b += bytes([0x0F, 0xAF, 0xC0 | ((dst & 7) << 3) | (src & 7)])
        else:
            self._rex(w, src, 0, dst)
            self.b += bytes([ALU_RR_OP[op], 0xC0 | ((src & 7) << 3) | (dst & 7)])

    def alu_rm(self, w, op, dst, base, disp=0):
        # dst = dst op [base + disp] (or cmp dst, [base + disp])
        if op == "MUL":
            self._mem(w, b"\x0F\xAF", dst, base, disp)
        else:
            # r/m as src -> opcode + 2 for ADD(03), SUB(2B), AND(23), OR(0B), XOR(33), CMP(3B)
            self._mem(w, bytes([ALU_RR_OP[op] + 2]), dst, base, disp)

    def alu_ri(self, w, op, dst, imm):
        sv = s64(imm) if w else s32(imm)
        if op == "MUL":
            if fits_i8(sv):
                self._rex(w, dst, 0, dst)
                self.b += bytes([0x6B, 0xC0 | ((dst & 7) << 3) | (dst & 7)]) + struct.pack("<b", sv)
            else:
                self._rex(w, dst, 0, dst)
                self.b += bytes([0x69, 0xC0 | ((dst & 7) << 3) | (dst & 7)]) + struct.pack("<i", sv)
            return
        if op == "TEST":
            self._rex(w, 0, 0, dst)
            self.b += bytes([0xF7, 0xC0 | (dst & 7)]) + struct.pack("<I", imm & M32)
            return
        ext = ALU_RI_EXT[op]
        if fits_i8(sv):
            self._rex(w, 0, 0, dst)
            self.b += bytes([0x83, 0xC0 | (ext << 3) | (dst & 7)]) + struct.pack("<b", sv)
        else:
            self._rex(w, 0, 0, dst)
            self.b += bytes([0x81, 0xC0 | (ext << 3) | (dst & 7)]) + struct.pack("<i", sv)

    def shift_ri(self, w, op, dst, imm):
        cnt = imm & (63 if w else 31)
        if cnt == 0:
            if not w:
                self.mov_rr(0, dst, dst)
            return
        ext = SHIFT_EXT[op]
        self._rex(w, 0, 0, dst)
        if cnt == 1:
            self.b += bytes([0xD1, 0xC0 | (ext << 3) | (dst & 7)])
        else:
            self.b += bytes([0xC1, 0xC0 | (ext << 3) | (dst & 7), cnt])

    def shift_cl(self, w, op, dst):
        ext = SHIFT_EXT[op]
        self._rex(w, 0, 0, dst)
        self.b += bytes([0xD3, 0xC0 | (ext << 3) | (dst & 7)])

    def setcc(self, cc, dst):
        self._rex(0, 0, 0, dst, force=(dst >= 4))
        self.b += bytes([0x0F, 0x90 | CC[cc], 0xC0 | (dst & 7)])
        self._rex(0, dst, 0, dst, force=(dst >= 4))
        self.b += bytes([0x0F, 0xB6, 0xC0 | ((dst & 7) << 3) | (dst & 7)])

    def cmov(self, cc, dst, src):
        self._rex(1, dst, 0, src)
        self.b += bytes([0x0F, 0x40 | CC[cc], 0xC0 | ((dst & 7) << 3) | (src & 7)])

    def lea_disp(self, w, dst, base, disp):
        self._mem(w, b"\x8D", dst, base, disp)

    def lea_sib(self, w, dst, base, idx, scale=1, disp=0):
        self._sib(w, b"\x8D", dst, base, idx, scale, disp)

    def lea_scale_disp(self, w, dst, idx, scale, disp):
        sc = 0 if scale == 1 else (1 if scale == 2 else (2 if scale == 4 else 3))
        self._rex(w, dst, idx, 0)
        self.b += bytes([0x8D, ((dst & 7) << 3) | 4, (sc << 6) | ((idx & 7) << 3) | 5])
        self.b += struct.pack("<i", s32(disp))

    def cmp_rsib(self, w, reg, base, idx, disp=0):
        self._sib(w, b"\x3B", reg, base, idx, 1, disp)

    def cmp_mi(self, base, disp, imm, width):
        if width == 1:
            self._mem(0, b"\x80", 7, base, disp)
            self.b.append(imm & 0xFF)
        else:
            w = 1 if width == 8 else 0
            sv = s64(imm) if w else s32(imm)
            if fits_i8(sv):
                self._mem(w, b"\x83", 7, base, disp)
                self.b += struct.pack("<b", sv)
            else:
                self._mem(w, b"\x81", 7, base, disp)
                self.b += struct.pack("<i", sv)

    def cmp_sibi(self, base, idx, disp, imm, width):
        if width == 1:
            self._sib(0, b"\x80", 7, base, idx, 1, disp)
            self.b.append(imm & 0xFF)
        else:
            w = 1 if width == 8 else 0
            sv = s64(imm) if w else s32(imm)
            if fits_i8(sv):
                self._sib(w, b"\x83", 7, base, idx, 1, disp)
                self.b += struct.pack("<b", sv)
            else:
                self._sib(w, b"\x81", 7, base, idx, 1, disp)
                self.b += struct.pack("<i", sv)

    def test_mi(self, base, disp, imm, width):
        if width == 1:
            self._mem(0, b"\xF6", 0, base, disp)
            self.b.append(imm & 0xFF)
        else:
            w = 1 if width == 8 else 0
            self._mem(w, b"\xF7", 0, base, disp)
            self.b += struct.pack("<I", imm & M32)

    def test_sibi(self, base, idx, disp, imm, width):
        if width == 1:
            self._sib(0, b"\xF6", 0, base, idx, 1, disp)
            self.b.append(imm & 0xFF)
        else:
            w = 1 if width == 8 else 0
            self._sib(w, b"\xF7", 0, base, idx, 1, disp)
            self.b += struct.pack("<I", imm & M32)

    def ld_mem(self, dst, base, disp, width):
        if width == 1:
            self._mem(0, b"\x0F\xB6", dst, base, disp)
        elif width == 2:
            self._mem(0, b"\x0F\xB7", dst, base, disp)
        elif width == -2:
            self._mem(0, b"\x0F\xBF", dst, base, disp)
        elif width == 4:
            self._mem(0, b"\x8B", dst, base, disp)
        else:
            self._mem(1, b"\x8B", dst, base, disp)

    def ld_sib(self, dst, base, idx, disp, width):
        if width == 1:
            self._sib(0, b"\x0F\xB6", dst, base, idx, 1, disp)
        elif width == 2:
            self._sib(0, b"\x0F\xB7", dst, base, idx, 1, disp)
        elif width == -2:
            self._sib(0, b"\x0F\xBF", dst, base, idx, 1, disp)
        elif width == 4:
            self._sib(0, b"\x8B", dst, base, idx, 1, disp)
        else:
            self._sib(1, b"\x8B", dst, base, idx, 1, disp)

    def alu_mi32(self, op, base, disp, imm):
        ext = ALU_RI_EXT[op]
        sv = s32(imm)
        if fits_i8(sv):
            self._mem(0, b"\x83", ext, base, disp)
            self.b += struct.pack("<b", sv)
        else:
            self._mem(0, b"\x81", ext, base, disp)
            self.b += struct.pack("<i", sv)

    def alu_sibi32(self, op, base, idx, disp, imm):
        ext = ALU_RI_EXT[op]
        sv = s32(imm)
        if fits_i8(sv):
            self._sib(0, b"\x83", ext, base, idx, 1, disp)
            self.b += struct.pack("<b", sv)
        else:
            self._sib(0, b"\x81", ext, base, idx, 1, disp)
            self.b += struct.pack("<i", sv)

    def st_mem_r(self, base, disp, src, width):
        if width == 1:
            self._mem(0, b"\x88", src, base, disp, force_rex=(src >= 4))
        elif width == 4:
            self._mem(0, b"\x89", src, base, disp)
        else:
            self._mem(1, b"\x89", src, base, disp)

    def st_sib_r(self, base, idx, disp, src, width):
        if width == 1:
            self._sib(0, b"\x88", src, base, idx, 1, disp, force_rex=(src >= 4))
        elif width == 4:
            self._sib(0, b"\x89", src, base, idx, 1, disp)
        else:
            self._sib(1, b"\x89", src, base, idx, 1, disp)

    def st_mem_i(self, base, disp, imm, width):
        if width == 1:
            self._mem(0, b"\xC6", 0, base, disp)
            self.b.append(imm & 0xFF)
        elif width == 4:
            self._mem(0, b"\xC7", 0, base, disp)
            self.b += struct.pack("<I", imm & M32)
        else:
            self._mem(1, b"\xC7", 0, base, disp)
            self.b += struct.pack("<i", s64(imm))

    def st_sib_i(self, base, idx, disp, imm, width):
        if width == 1:
            self._sib(0, b"\xC6", 0, base, idx, 1, disp)
            self.b.append(imm & 0xFF)
        elif width == 4:
            self._sib(0, b"\xC7", 0, base, idx, 1, disp)
            self.b += struct.pack("<I", imm & M32)
        else:
            self._sib(1, b"\xC7", 0, base, idx, 1, disp)
            self.b += struct.pack("<i", s64(imm))


class VStack(object):
    """Lazy virtual operand stack over [rdi] memory stack + SCRATCH registers."""

    def __init__(self, asm, bal_guard=False):
        self.a = asm
        self.bal_guard = bal_guard
        self.rdi_added = False
        self.s = []          # bottom-to-top: ("imm32", v), ("imm64", v), ("loc", k), ("reg", r)
        self.rm = {}         # local k -> register r
        self.slot = {}       # local k -> byte offset from rsi
        self.checked = {}    # ("loc", k) or ("loc_off", k, c) -> max checked end offset (<= 0x7FFFFFFF)
        self.reg_origin = {} # scratch reg r -> ("loc_off", k, c)
        self.scratch = SCRATCH

    def add_rdi(self, n):
        self.rdi_added = True
        self.a.alu_ri(1, "ADD", RDI, n)
        if self.bal_guard:
            self.a.alu_rm(1, "CMP", RDI, RBP, 0x58)
            self.a.jcc("a", "t111")

    def sub_rdi(self, n):
        self.a.alu_ri(1, "SUB", RDI, n)
        if self.bal_guard:
            self.a.alu_rm(1, "CMP", RDI, RBP, 0x70)
            self.a.jcc("b", "t119")

    def reset_proc(self, rm, slot, scratch=SCRATCH):
        self.s = []
        self.rm = rm
        self.slot = slot
        self.checked = {}
        self.reg_origin = {}
        self.scratch = scratch

    def invalidate_local_checked(self, k):
        if self.checked:
            for ck in [x for x in self.checked if x[1] == k]:
                del self.checked[ck]
        if self.reg_origin:
            for rk in [r for r, v in self.reg_origin.items() if v[1] == k]:
                del self.reg_origin[rk]

    def used_regs(self):
        return {v[1] for v in self.s if v[0] == "reg"}

    def _store_v_to_rdi(self, v, off, avoid=()):
        a = self.a
        k = v[0]
        if k == "reg":
            a.st_mem_r(RDI, off, v[1], 8)
            return
        if k == "loc" and v[1] in self.rm:
            a.st_mem_r(RDI, off, self.rm[v[1]], 8)
            return
        if k in ("imm32", "imm64"):
            val = v[1]
            if (k == "imm32" and val < 0x80000000) or (k == "imm64" and fits_i32(s64(val))):
                a.st_mem_i(RDI, off, val, 8)
                return
        used = self.used_regs() | set(avoid)
        free = [r for r in self.scratch if r not in used]
        if free:
            r, need_save = free[0], False
        else:
            r, need_save = self.scratch[-1], True
            a.push_r(r)
        if k == "loc":
            a.ld_mem(r, RSI, self.slot[v[1]], 8)
        elif k in ("loc_off", "loc_off_raw"):
            a.lea_disp(0, r, self.rm[v[1]], v[2])
        else:
            a.mov_ri(r, v[1], k == "imm64")
        a.st_mem_r(RDI, off, r, 8)
        if need_save:
            a.pop_r(r)

    def _pick_tmp(self, avoid=()):
        used = self.used_regs() | set(avoid)
        for r in self.scratch:
            if r not in used:
                return r
        raise RuntimeError("no scratch register")

    def spill_prefix(self, n, avoid=()):
        if n <= 0:
            return
        if n > len(self.s):
            n = len(self.s)
        a = self.a
        items = self.s[:n]
        self.s = self.s[n:]
        # Keep any registers still needed by items[j+1:] in avoid while storing items[j]
        rem_regs = [v[1] for v in items if v[0] == "reg"]
        avoid_base = set(avoid)
        for j, v in enumerate(items):
            if v[0] == "reg":
                rem_regs.remove(v[1])
            self._store_v_to_rdi(v, 8 * j, avoid_base | set(rem_regs))
        self.add_rdi(8 * n)

    def flush(self, keep=0, avoid=()):
        n = len(self.s) - keep
        if n <= 0:
            return
        a = self.a
        if keep == 0:
            a.flush_pcs.append(a.cur_pc)
            if len(a.flush_pcs) == a.drop_at:
                self.s = []
                return
        self.spill_prefix(n, avoid)

    def alloc_reg(self, avoid=()):
        avoid_s = set(avoid)
        used = self.used_regs() | avoid_s
        for r in self.scratch:
            if r not in used:
                self.reg_origin.pop(r, None)
                return r
        for i, v in enumerate(self.s):
            if v[0] == "reg" and v[1] not in avoid_s:
                self.spill_prefix(i + 1, avoid_s)
                return self.alloc_reg(avoid)
        self.spill_prefix(len(self.s), avoid_s)
        for r in self.scratch:
            if r not in avoid_s:
                self.reg_origin.pop(r, None)
                return r
        raise RuntimeError("alloc_reg failed")

    def evict_reg(self, r, avoid=()):
        avoid_s = set(avoid)
        for i, v in enumerate(self.s):
            if v[0] == "reg" and v[1] == r:
                used = self.used_regs() | avoid_s | {r}
                for r2 in self.scratch:
                    if r2 not in used:
                        self.a.mov_rr(1, r2, r)
                        self.s[i] = ("reg", r2)
                        if r in self.reg_origin:
                            self.reg_origin[r2] = self.reg_origin.pop(r)
                        else:
                            self.reg_origin.pop(r2, None)
                        return
                self.spill_prefix(i + 1, avoid_s)
                return

    def evict_local(self, k, avoid=()):
        # Materialize any ("loc", k), ("loc_off", k, c), or ("loc_off_raw", k, c) currently sitting on vstack before local k is modified
        idxs = [i for i, v in enumerate(self.s) if v[0] in ("loc", "loc_off", "loc_off_raw") and v[1] == k]
        if not idxs:
            return
        avoid_s = set(avoid)
        for idx in idxs:
            if idx >= len(self.s) or not (self.s[idx][0] in ("loc", "loc_off", "loc_off_raw") and self.s[idx][1] == k):
                continue
            used = self.used_regs() | avoid_s
            free = [r for r in self.scratch if r not in used]
            if free:
                r = free[0]
                if self.s[idx][0] in ("loc_off", "loc_off_raw"):
                    self.a.lea_disp(0, r, self.rm[k], self.s[idx][2])
                else:
                    self.load_local_to(k, r)
                self.s[idx] = ("reg", r)
            else:
                self.spill_prefix(idx + 1, avoid_s)
                self.evict_local(k, avoid_s)
                return

    def load_local_to(self, k, r):
        if k in self.rm:
            self.a.mov_rr(1, r, self.rm[k])
        else:
            self.a.ld_mem(r, RSI, self.slot[k], 8)

    def store_val_to_local(self, k, v):
        a = self.a
        if k in self.rm:
            dr = self.rm[k]
            if v[0] == "reg":
                a.mov_rr(1, dr, v[1])
            elif v[0] == "loc":
                self.load_local_to(v[1], dr)
            elif v[0] in ("loc_off", "loc_off_raw"):
                a.lea_disp(0, dr, self.rm[v[1]], v[2])
            else:
                a.mov_ri(dr, v[1], v[0] == "imm64")
        else:
            off = self.slot[k]
            if v[0] == "reg":
                a.st_mem_r(RSI, off, v[1], 8)
            elif v[0] == "loc":
                lk = v[1]
                if lk in self.rm:
                    a.st_mem_r(RSI, off, self.rm[lk], 8)
                else:
                    r = self.alloc_reg()
                    a.ld_mem(r, RSI, self.slot[lk], 8)
                    a.st_mem_r(RSI, off, r, 8)
            elif v[0] in ("loc_off", "loc_off_raw"):
                r = self.alloc_reg()
                a.lea_disp(0, r, self.rm[v[1]], v[2])
                a.st_mem_r(RSI, off, r, 8)
            else:
                val = v[1]
                if v[0] == "imm32":
                    if val < 0x80000000:
                        a.st_mem_i(RSI, off, val, 8)
                    else:
                        r = self.alloc_reg()
                        a.mov_ri(r, val, False)
                        a.st_mem_r(RSI, off, r, 8)
                elif fits_i32(s64(val)):
                    a.st_mem_i(RSI, off, val, 8)
                else:
                    r = self.alloc_reg()
                    a.mov_ri(r, val, True)
                    a.st_mem_r(RSI, off, r, 8)

    def pop_v(self, avoid=()):
        if self.s:
            return self.s.pop()
        r = self.alloc_reg(avoid)
        self.sub_rdi(8)
        self.a.ld_mem(r, RDI, 0, 8)
        return ("reg", r)

    def materialize(self, v, avoid=()):
        """Ensure v is in a register. Returns (reg, is_owned_scratch)."""
        if v[0] == "reg":
            return v[1], True
        if v[0] == "loc" and v[1] in self.rm:
            return self.rm[v[1]], False
        r = self.alloc_reg(avoid)
        if v[0] == "loc":
            self.a.ld_mem(r, RSI, self.slot[v[1]], 8)
        elif v[0] in ("loc_off", "loc_off_raw"):
            self.a.lea_disp(0, r, self.rm[v[1]], v[2])
            self.reg_origin[r] = ("loc_off", v[1], v[2])
        else:
            self.a.mov_ri(r, v[1], v[0] == "imm64")
        return r, True

    def materialize_writable(self, v, avoid=()):
        """Ensure v is in an owned writable scratch register."""
        if v[0] == "reg" and v[1] not in avoid:
            return v[1]
        r = self.alloc_reg(avoid)
        if v[0] == "reg":
            self.a.mov_rr(1, r, v[1])
        elif v[0] == "loc":
            self.load_local_to(v[1], r)
        elif v[0] in ("loc_off", "loc_off_raw"):
            self.a.lea_disp(0, r, self.rm[v[1]], v[2])
        else:
            self.a.mov_ri(r, v[1], v[0] == "imm64")
        return r

    def move_v_to(self, v, dst):
        if v[0] == "reg":
            self.a.mov_rr(1, dst, v[1])
        elif v[0] == "loc":
            self.load_local_to(v[1], dst)
        elif v[0] in ("loc_off", "loc_off_raw"):
            self.a.lea_disp(0, dst, self.rm[v[1]], v[2])
        else:
            self.a.mov_ri(dst, v[1], v[0] == "imm64")

    def pop_to(self, dst):
        v = self.pop_v() if self.s else None
        self.evict_reg(dst, avoid=(v[1],) if (v and v[0] == "reg") else ())
        if v is None:
            self.sub_rdi(8)
            self.a.ld_mem(dst, RDI, 0, 8)
        else:
            self.move_v_to(v, dst)

    def pop2_to_ac(self):
        # Pop top -> RCX, next -> RAX (matches POP_C + POP_A order)
        vr = self.pop_v() if self.s else None
        vl = self.pop_v(avoid=(vr[1],) if vr and vr[0] == "reg" else ()) if self.s else None
        # Flush any remaining regs that might collide? Just evict RAX and RCX from remaining vstack
        avoid = set()
        if vr and vr[0] == "reg":
            avoid.add(vr[1])
        if vl and vl[0] == "reg":
            avoid.add(vl[1])
        self.evict_reg(RAX, avoid)
        self.evict_reg(RCX, avoid | {RAX})
        # Carefully handle vr/vl when one is in RAX and the other is in RCX
        if vr is not None and vl is not None:
            if vr == ("reg", RAX) and vl == ("reg", RCX):
                self.a.raw("48 91")  # xchg rax, rcx
            elif vl == ("reg", RCX):
                self.a.mov_rr(1, RAX, RCX)
                self.move_v_to(vr, RCX)
            else:
                self.move_v_to(vr, RCX)
                self.move_v_to(vl, RAX)
        elif vr is not None:
            # vl comes from memory [rdi-8]
            if vr == ("reg", RAX):
                self.a.mov_rr(1, RCX, RAX)
            else:
                self.move_v_to(vr, RCX)
            self.sub_rdi(8)
            self.a.ld_mem(RAX, RDI, 0, 8)
        else:
            self.sub_rdi(16)
            self.a.ld_mem(RCX, RDI, 8, 8)
            self.a.ld_mem(RAX, RDI, 0, 8)


def _float_fixed(t, o):
    d = t == "F64"
    ld2 = (POP_C + POP_A + X0A + X1C) if d else (POP_C + POP_A + S0A + S1C)
    ld1 = (POP_A + X0A) if d else (POP_A + S0A)
    st = (AX0 if d else AS0) + PUSH_A
    pre = "F2 " if d else "F3 "
    if o in FARITH:
        return ld2 + pre + "0F " + FARITH[o] + " C1 " + st
    if o == "SQRT":
        return ld1 + pre + "0F 51 C0 " + st
    if o in FCMP:
        rm, setcc = FCMP[o]
        return ld2 + ("66 " if d else "") + "0F 2E " + rm + " " + setcc + " " + SETB + " " + PUSH_A
    if o == "ABS":
        return POP_A + (" 48 0F BA F0 3F " if d else " 25 FF FF FF 7F ") + PUSH_A
    if o == "NEG":
        return POP_A + (" 48 0F BA F8 3F " if d else " 35 00 00 00 80 ") + PUSH_A
    if o == "COPYSIGN":
        return POP_C + POP_A + (" 48 0F BA F0 3F 48 C1 E9 3F 48 C1 E1 3F 48 09 C8 " if d else " 25 FF FF FF 7F 81 E1 00 00 00 80 09 C8 ") + PUSH_A
    if o == "CONVERT_I32_S":
        return POP_A + pre + "0F 2A C0 " + st
    if o in ("CONVERT_I32_U", "CONVERT_I64_S"):
        return POP_A + pre + "48 0F 2A C0 " + st
    if o == "DEMOTE_F64":
        return POP_A + X0A + "F2 0F 5A C0 " + AS0 + PUSH_A
    if o == "PROMOTE_F32":
        return POP_A + S0A + "F3 0F 5A C0 " + AX0 + PUSH_A
    return None


def _emit_minmax(a, d, is_min):
    uc = "66 0F 2E " if d else "0F 2E "
    take_y, neq, done = a.new(), a.new(), a.new()
    a.raw(POP_C + POP_A + ((X0A + X1C) if d else (S0A + S1C)))
    nan_x, nan_y = a.new(), a.new()
    a.raw(uc + "C9")        # second operand checked first when both are NaN
    a.jcc("p", nan_y)
    a.raw(uc + "C0")
    a.jcc("p", nan_x)
    a.raw(uc + "C1")
    a.jcc("ne", neq)
    a.raw("48 09 C8" if is_min else "48 21 C8")
    a.jmp(done)
    a.label(neq)
    a.jcc("b" if is_min else "a", done)
    a.label(take_y)
    a.raw("48 89 C8")
    a.jmp(done)
    a.label(nan_y)
    a.raw("48 89 C8")
    a.label(nan_x)
    a.raw(QUIET64 if d else QUIET32)
    a.label(done)
    a.raw(PUSH_A)


def _emit_convert_u64(a, d):
    pre = "F2 " if d else "F3 "
    big, done = a.new(), a.new()
    a.raw(POP_A + "48 85 C0")
    a.jcc("s", big)
    a.raw(pre + "48 0F 2A C0")
    a.jmp(done)
    a.label(big)
    a.raw("48 89 C1 48 D1 E8 83 E1 01 48 09 C8 " + pre + "48 0F 2A C0 " + pre + "0F 58 C0")
    a.label(done)
    a.raw((AX0 if d else AS0) + PUSH_A)


def _emit_trunc(a, dst64, src64, signed, sat):
    nan, low, high, done = a.new(), a.new(), a.new(), a.new()
    a.raw(POP_A + (X0A if src64 else S0A + "F3 0F 5A C0") + "66 0F 2E C0")
    a.jcc("p", nan)
    if dst64 and signed:
        lob, incl = -2.0 ** 63, True
    elif signed:
        lob, incl = -2147483649.0, False
    else:
        lob, incl = -1.0, False
    hib = 2.0 ** (64 if dst64 else 32) / (2 if signed else 1)
    a.raw("48 B9")
    a.i64(d2b(lob))
    a.raw(X1C + "66 0F 2E C1")
    a.jcc("b" if incl else "be", low)
    a.raw("48 B9")
    a.i64(d2b(hib))
    a.raw(X1C + "66 0F 2E C1")
    a.jcc("ae", high)
    if dst64 and not signed:
        small = a.new()
        a.raw("48 B9")
        a.i64(d2b(2.0 ** 63))
        a.raw(X1C + "66 0F 2E C1")
        a.jcc("b", small)
        a.raw("F2 0F 5C C1 F2 48 0F 2C C0 48 0F BA F8 3F")
        a.jmp(done)
        a.label(small)
    a.raw("F2 48 0F 2C C0" if (dst64 or not signed) else "F2 0F 2C C0")
    if not dst64:
        a.raw("89 C0")
    a.jmp(done)
    bits = 64 if dst64 else 32
    lo, hi = ((1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)
    a.label(nan)
    if sat:
        a.raw("31 C0")
        a.jmp(done)
    else:
        a.jmp("t116")
    a.label(low)
    if sat:
        a.raw("48 B8")
        a.i64(lo)
        a.jmp(done)
    else:
        a.jmp("t117")
    a.label(high)
    if sat:
        a.raw("48 B8")
        a.i64(hi)
    else:
        a.jmp("t117")
    a.label(done)
    a.raw(PUSH_A)


def _emit_round(a, d, mode):
    done, skip, big = a.new(), a.new(), a.new()
    if d:
        a.raw(POP_A + "48 89 C1 48 0F BA F1 3F 48 BA")
        a.i64(0x4330000000000000)
        a.raw("48 39 D1")
        a.jcc("ae", big)
        a.raw(X0A)
    else:
        a.raw(POP_A + "89 C1 81 E1 FF FF FF 7F 81 F9 00 00 00 4B")
        a.jcc("ae", big)
        a.raw(S0A + "F3 0F 5A C0 66 48 0F 7E C1 48 0F BA F1 3F 48 BA")
        a.i64(0x4330000000000000)
    if mode == "NEAREST":
        a.raw("66 48 0F 6E C9 66 48 0F 6E D2 F2 0F 58 CA F2 0F 5C CA")
    else:
        a.raw("F2 48 0F 2C C8 F2 48 0F 2A C9")
        if mode != "TRUNC":
            a.raw("66 0F 2E C8")
            a.jcc("be" if mode == "FLOOR" else "ae", skip)
            a.raw("48 B9")
            a.i64(d2b(1.0))
            a.raw("66 48 0F 6E D1 " + ("F2 0F 5C CA" if mode == "FLOOR" else "F2 0F 58 CA"))
    a.label(skip)
    if d:
        a.raw("66 48 0F 7E C9 48 0F BA F1 3F 48 C1 E8 3F 48 C1 E0 3F 48 09 C8")
    else:
        a.raw("F2 0F 5A C9 66 48 0F 7E C9 81 E1 FF FF FF 7F 25 00 00 00 80 09 C8")
    a.jmp(done)
    a.label(big)
    if d:
        a.raw("48 BA")
        a.i64(0x7FF0000000000000)
        a.raw("48 39 D1")
        a.jcc("be", done)
        a.raw(QUIET64)
    else:
        a.raw("81 F9 00 00 80 7F")
        a.jcc("be", done)
        a.raw(QUIET32)
    a.label(done)
    a.raw(PUSH_A)


def emit_float(a, name):
    p = name.split("_")
    t, o = p[1], "_".join(p[2:])
    if t in ("F32", "F64"):
        fixed = _float_fixed(t, o)
        if fixed is not None:
            a.raw(fixed)
        elif o in ("MIN", "MAX"):
            _emit_minmax(a, t == "F64", o == "MIN")
        elif o in FROUND:
            _emit_round(a, t == "F64", o)
        elif o == "CONVERT_I64_U":
            _emit_convert_u64(a, t == "F64")
        else:
            raise KeyError(name)
    else:
        _emit_trunc(a, t == "I64", "F64" in o, o.endswith("_S"), "SAT" in o)


def _fold_bin(name, lv, rv):
    if name == "ADD":
        return ("imm32", (lv + rv) & M32)
    if name == "SUB":
        return ("imm32", (lv - rv) & M32)
    if name == "MUL":
        return ("imm32", (lv * rv) & M32)
    if name == "SHL":
        return ("imm32", (lv << (rv & 31)) & M32)
    if name == "SHRU":
        return ("imm32", ((lv & M32) >> (rv & 31)) & M32)
    if name == "SHRS":
        return ("imm32", (s32(lv) >> (rv & 31)) & M32)
    if name == "ROTR":
        c = rv & 31
        v = lv & M32
        return ("imm32", ((v >> c) | ((v << ((32 - c) & 31)) & M32)) & M32)
    if name == "ADD64":
        return ("imm64", (lv + rv) & M64)
    if name == "SUB64":
        return ("imm64", (lv - rv) & M64)
    if name == "MUL64":
        return ("imm64", (lv * rv) & M64)
    if name == "SHL64":
        return ("imm64", (lv << (rv & 63)) & M64)
    if name == "SHRU64":
        return ("imm64", ((lv & M64) >> (rv & 63)) & M64)
    if name == "SHRS64":
        return ("imm64", (s64(lv) >> (rv & 63)) & M64)
    if name == "ROTR64":
        c = rv & 63
        v = lv & M64
        return ("imm64", ((v >> c) | ((v << ((64 - c) & 63)) & M64)) & M64)
    if name == "ROTL64":
        c = rv & 63
        v = lv & M64
        return ("imm64", (((v << c) & M64) | (v >> ((64 - c) & 63))) & M64)
    if name == "EQ":
        return ("imm32", 1 if lv == rv else 0)
    if name == "LTU":
        return ("imm32", 1 if lv < rv else 0)
    return None


OP_BY_NAME = {v[0]: k for k, v in B.OPS.items()}


def _inline_blex(u, ins, pcs, names, targets, pinfo, pnout, maxh):
    """BLEX-level 1-level inliner for small non-loop, non-recursive fast procedures."""
    n = len(pcs)
    pc_idx = {p: i for i, p in enumerate(pcs)}
    starts = [i for i in range(n) if names[i] == "PROC"]
    p_span = {}
    p_props = {}
    pcall_sites = {}
    hot_sites = {}
    # Pass 1: analyze each proc
    for si, s in enumerate(starts):
        e = starts[si + 1] if si + 1 < len(starts) else n
        pc = pcs[s]
        p_span[pc] = (s, e)
        nin, cnt = pinfo[pc]
        nout = pnout[pc]
        nlocs = nin + cnt
        plen = e - s
        has_loop = False
        has_big_jtab = False
        has_bad = False
        n_calls = 0
        callees = set()
        for j in range(s + 1, e):
            nm = names[j]
            arg = ins[pcs[j]][1]
            if nm == "PCALL":
                n_calls += 1
                callees.add(arg)
            elif nm == "CALLI":
                n_calls += 1
            elif nm in ("HOST", "MGROW", "FILL", "MOVE", "RESP"):
                has_bad = True
                if nm == "HOST":
                    n_calls += 1
            elif nm == "JTAB":
                has_bad = True
                if len(arg) >= 16:
                    has_big_jtab = True
                lo_t = min(arg)
                if lo_t in pc_idx and pc_idx[lo_t] <= j and pc_idx[lo_t] > s:
                    has_loop = True
            elif nm in ("JMP", "JZ", "JNZ") and arg in pc_idx and pc_idx[arg] <= j and pc_idx[arg] > s:
                has_loop = True
        skip_lsets = False
        if nin <= 4 and nout <= 1 and s + nin < e:
            ok = True
            for k in range(nin):
                idx_k = s + 1 + k
                if names[idx_k] != "LSET" or ins[pcs[idx_k]][1] != nin - 1 - k or pcs[idx_k] in targets:
                    ok = False
                    break
            skip_lsets = ok
        # Skip pure trampolines (tramp_id already eliminates them with 0 code growth)
        tramp_like = (skip_lsets and n_calls == 1 and not has_loop and plen <= nin + 7
                      and e - (s + 1 + nin) >= 2 and names[e - 1] == "PRET" and names[e - 2] == "PCALL")
        # Read set & definite-write locals
        read_set = set()
        for j in range(s + 1, e):
            if names[j] == "LGET":
                read_set.add(ins[pcs[j]][1])
        def_written = set(range(nin))
        seen_read = set()
        for j in range(s + 1 + (nin if skip_lsets else 0), e):
            if pcs[j] in targets:
                break
            nm = names[j]
            if nm == "LGET":
                seen_read.add(ins[pcs[j]][1])
            elif nm == "LSET":
                k = ins[pcs[j]][1]
                if k not in seen_read:
                    def_written.add(k)
            elif nm in ("JMP", "JZ", "JNZ", "JTAB", "PRET", "TRAP", "RESP"):
                break
        zero_locs = sorted(k for k in read_set if k >= nin and k not in def_written)
        p_props[pc] = (plen, nin, nout, nlocs, has_loop, has_big_jtab, has_bad, n_calls,
                       callees, skip_lsets, tramp_like, zero_locs)
        is_hot_caller = has_loop or has_big_jtab
        for j in range(s + 1, e):
            if names[j] == "PCALL":
                q = ins[pcs[j]][1]
                pcall_sites[q] = pcall_sites.get(q, 0) + 1
                if is_hot_caller:
                    hot_sites[q] = hot_sites.get(q, 0) + 1
    # Decide inline mode per callee: None, "all", "hot", or "jtab"
    inl_mode = {}
    for pc, props in p_props.items():
        plen, nin, nout, nlocs, has_loop, _hbj, has_bad, n_calls, callees, skip_lsets, tramp_like, _zl = props
        if (nin <= 4 and nout <= 1 and skip_lsets and not has_loop and not has_bad
                and pc not in callees and n_calls <= 2 and not tramp_like and nlocs <= 16 and plen <= 90):
            st_all = pcall_sites.get(pc, 0)
            st_hot = hot_sites.get(pc, 0)
            if n_calls <= 1 and plen <= 45:
                if st_all > 0 and ((n_calls == 0 and plen * st_all <= 8000) or (plen <= 35 and plen * st_all <= 6000)):
                    inl_mode[pc] = "all"
                elif plen <= 25 and st_hot > 0 and plen * st_hot <= 8000:
                    inl_mode[pc] = "hot"
                elif plen <= 20 and st_hot > 0:
                    inl_mode[pc] = "jtab"
            elif st_all > 0 and st_all <= 4 and plen * st_all <= 1500:
                inl_mode[pc] = "all"
            elif st_hot > 0 and st_hot <= 3 and plen * st_hot <= 1200:
                inl_mode[pc] = "hot"
    if not inl_mode:
        return ins, pcs, names, targets, pinfo, maxh
    # Pass 2: expand eligible PCALL sites
    op_nop = OP_BY_NAME["CAST_F32"]
    op_push = OP_BY_NAME["PUSH"]
    op_lset = OP_BY_NAME["LSET"]
    op_jmp = OP_BY_NAME["JMP"]
    new_ins = {}
    new_pcs = []
    new_names = []
    new_pinfo = dict(pinfo)
    new_maxh = dict(maxh)
    site_id = 0
    for si, s in enumerate(starts):
        e = starts[si + 1] if si + 1 < len(starts) else n
        p_pc = pcs[s]
        p_plen, p_nin, _pnout, p_nlocs, p_loop, p_jtab, _pbad, _pnc, _pcal, _psl, _ptl, _pzl = p_props[p_pc]
        is_hot = p_loop or p_jtab
        max_add = 4500 if p_jtab else (3000 if p_plen >= 2000 else 350)
        added = 0
        extra_locs = 0
        max_q_h = 0
        for j in range(s, e):
            orig_pc = pcs[j]
            nm = names[j]
            if nm == "PCALL":
                q_pc = ins[orig_pc][1]
                md = inl_mode.get(q_pc)
                if md is not None and (md == "all" or (md == "hot" and is_hot) or (md == "jtab" and p_jtab)) and q_pc != p_pc:
                    q_props = p_props[q_pc]
                    q_plen, q_nin, _qnout, q_nlocs, _ql, _qbj, _qb, q_nc, q_callees, _qsl, _qtl, q_zlocs = q_props
                    if p_pc not in q_callees and added + q_plen <= max_add and p_nlocs + q_nlocs <= 250:
                        site_id += 1
                        qs, qe = p_span[q_pc]
                        base_loc = p_nlocs
                        if orig_pc in targets:
                            new_ins[orig_pc] = (op_nop, None, 0)
                            new_pcs.append(orig_pc)
                            new_names.append("CAST_F32")
                        # Preserve exact fuel and call-depth semantics at the inlined call site
                        k_ent = ("in", site_id, "enter")
                        new_ins[k_ent] = (0, q_nc > 0, 0)
                        new_pcs.append(k_ent)
                        new_names.append("_INL_ENTER")
                        # Emit param LSETs
                        for t in range(qs + 1, qs + 1 + q_nin):
                            t_op, t_arg, _ = ins[pcs[t]]
                            k_pc = ("in", site_id, pcs[t])
                            new_ins[k_pc] = (t_op, base_loc + t_arg, 0)
                            new_pcs.append(k_pc)
                            new_names.append("LSET")
                        # Emit zero-init for non-def-written locals of Q
                        for zi, zk in enumerate(q_zlocs):
                            kp = ("in", site_id, "zp", zi)
                            ks = ("in", site_id, "zs", zi)
                            new_ins[kp] = (op_push, 0, 0)
                            new_pcs.append(kp)
                            new_names.append("PUSH")
                            new_ins[ks] = (op_lset, base_loc + zk, 0)
                            new_pcs.append(ks)
                            new_names.append("LSET")
                        end_pc = ("in", site_id, "end")
                        need_end = False
                        for t in range(qs + 1 + q_nin, qe):
                            t_pc = pcs[t]
                            t_nm = names[t]
                            t_op, t_arg, _ = ins[t_pc]
                            k_pc = ("in", site_id, t_pc)
                            if t_nm == "PRET":
                                if t == qe - 1:
                                    if t_pc in targets:
                                        new_ins[k_pc] = (op_nop, None, 0)
                                        new_pcs.append(k_pc)
                                        new_names.append("CAST_F32")
                                else:
                                    need_end = True
                                    new_ins[k_pc] = (op_jmp, end_pc, 0)
                                    new_pcs.append(k_pc)
                                    new_names.append("JMP")
                            elif t_nm in ("LGET", "LSET"):
                                new_ins[k_pc] = (t_op, base_loc + t_arg, 0)
                                new_pcs.append(k_pc)
                                new_names.append(t_nm)
                            elif t_nm in ("JMP", "JZ", "JNZ"):
                                new_ins[k_pc] = (t_op, ("in", site_id, t_arg), 0)
                                new_pcs.append(k_pc)
                                new_names.append(t_nm)
                            else:
                                new_ins[k_pc] = (t_op, t_arg, 0)
                                new_pcs.append(k_pc)
                                new_names.append(t_nm)
                        if need_end:
                            new_ins[end_pc] = (op_nop, None, 0)
                            new_pcs.append(end_pc)
                            new_names.append("CAST_F32")
                        if q_nc > 0:
                            k_ext = ("in", site_id, "exit")
                            new_ins[k_ext] = (0, True, 0)
                            new_pcs.append(k_ext)
                            new_names.append("_INL_EXIT")
                        added += q_plen
                        if q_nlocs > extra_locs:
                            extra_locs = q_nlocs
                        qh = maxh.get(q_pc, 0)
                        if qh > max_q_h:
                            max_q_h = qh
                        continue
            new_ins[orig_pc] = ins[orig_pc]
            new_pcs.append(orig_pc)
            new_names.append(nm)
        if extra_locs:
            new_pinfo[p_pc] = (pinfo[p_pc][0], pinfo[p_pc][1] + extra_locs)
        if max_q_h:
            new_maxh[p_pc] = maxh.get(p_pc, 0) + max_q_h
    new_targets = set(new_pinfo)
    for k_pc, (op_, arg_, _ln) in new_ins.items():
        if op_ not in B.OPS:
            continue
        nm_ = B.OPS[op_][0]
        if nm_ in ("JMP", "JZ", "JNZ"):
            new_targets.add(arg_)
        elif nm_ == "JTAB":
            new_targets.update(arg_)
    return new_ins, new_pcs, new_names, new_targets, new_pinfo, new_maxh


def _analyze_checked(pcs, names, ins, pc_idx, targets, max_mem_possible):
    """Procedure-wide forward Kildall dataflow for definitely-bounds-checked locals.
    Returns {target_pc: {local_k: min_checked_end_off}}."""
    n = len(pcs)
    starts = [i for i in range(n) if names[i] == "PROC"]
    res = {}
    ld_sz = {"LD8": 1, "LD32": 4, "LD64": 8}
    st_sz = {"ST8": 1, "ST32": 4, "ST64": 8}
    can_off = max_mem_possible <= 0x40000000
    for si, s in enumerate(starts):
        e = starts[si + 1] if si + 1 < len(starts) else n
        if e - s <= 4:
            continue
        # Partition into basic blocks
        b_starts = [s + 1]
        for j in range(s + 2, e):
            if pcs[j] in targets or names[j - 1] in ("JMP", "JZ", "JNZ", "JTAB", "PRET", "TRAP", "RESP"):
                b_starts.append(j)
        nb = len(b_starts)
        if nb <= 1:
            continue
        b_ends = b_starts[1:] + [e]
        idx_to_b = {b_starts[b]: b for b in range(nb)}
        succs = [[] for _ in range(nb)]
        for b in range(nb):
            last = b_ends[b] - 1
            nm = names[last]
            arg = ins[pcs[last]][1]
            if nm == "JMP":
                ti = pc_idx.get(arg)
                if ti in idx_to_b:
                    succs[b].append(idx_to_b[ti])
            elif nm in ("JZ", "JNZ"):
                if b + 1 < nb:
                    succs[b].append(b + 1)
                ti = pc_idx.get(arg)
                if ti in idx_to_b:
                    succs[b].append(idx_to_b[ti])
            elif nm == "JTAB":
                seen_s = set()
                for t_ in arg:
                    ti = pc_idx.get(t_)
                    if ti in idx_to_b and idx_to_b[ti] not in seen_s:
                        seen_s.add(idx_to_b[ti])
                        succs[b].append(idx_to_b[ti])
            elif nm not in ("PRET", "TRAP", "RESP"):
                if b + 1 < nb:
                    succs[b].append(b + 1)
        in_map = [None] * nb
        in_map[0] = {}
        wl = [0]
        in_wl = {0}
        head = 0
        while head < len(wl):
            b = wl[head]
            head += 1
            in_wl.discard(b)
            c = dict(in_map[b])
            st = []
            for j in range(b_starts[b], b_ends[b]):
                nm = names[j]
                arg = ins[pcs[j]][1]
                if nm == "LGET":
                    st.append(("loc", arg))
                elif nm == "PUSH":
                    st.append(("imm", arg & M32))
                elif nm == "DUP":
                    st.append(st[-1] if st else None)
                elif nm == "DROP":
                    if st:
                        st.pop()
                elif nm == "SWAP":
                    if len(st) >= 2:
                        st[-1], st[-2] = st[-2], st[-1]
                    else:
                        st.clear()
                elif nm == "LSET":
                    v_set = st.pop() if st else None
                    if c:
                        prev_chk = -1
                        if (can_off and v_set is not None and v_set[0] == "loc_off"
                                and 0 <= v_set[2] <= 0x10000000):
                            prev_chk = c.get(("loc", v_set[1]), -1)
                        for ck in [x for x in c if x[1] == arg]:
                            del c[ck]
                        if prev_chk >= 0 and prev_chk > v_set[2]:
                            c[("loc", arg)] = prev_chk - v_set[2]
                elif nm == "ADD":
                    if len(st) >= 2:
                        rv = st.pop()
                        lv = st.pop()
                        if lv is not None and lv[0] == "loc" and rv is not None and rv[0] == "imm" and 0 <= rv[1] <= 0x10000000:
                            st.append(("loc_off", lv[1], rv[1]))
                        else:
                            st.append(None)
                    else:
                        st.clear()
                elif nm in ld_sz:
                    sz = ld_sz[nm]
                    av = st.pop() if st else None
                    if av is not None:
                        if av[0] == "loc":
                            eo = arg + sz
                            if eo <= 0x7FFFFFFF and eo > c.get(av, -1):
                                c[av] = eo
                        elif av[0] == "loc_off":
                            eo = arg + sz
                            if eo <= 0x7FFFFFFF and eo > c.get(av, -1):
                                c[av] = eo
                            lk_key = ("loc", av[1])
                            if can_off and lk_key in c:
                                eo2 = av[2] + arg + sz
                                if eo2 <= 0x7FFFFFFF and eo2 > c[lk_key]:
                                    c[lk_key] = eo2
                    st.append(None)
                elif nm in st_sz:
                    sz = st_sz[nm]
                    if len(st) >= 2:
                        st.pop()
                        av = st.pop()
                        if av is not None:
                            if av[0] == "loc":
                                eo = arg + sz
                                if eo <= 0x7FFFFFFF and eo > c.get(av, -1):
                                    c[av] = eo
                            elif av[0] == "loc_off":
                                eo = arg + sz
                                if eo <= 0x7FFFFFFF and eo > c.get(av, -1):
                                    c[av] = eo
                                lk_key = ("loc", av[1])
                                if can_off and lk_key in c:
                                    eo2 = av[2] + arg + sz
                                    if eo2 <= 0x7FFFFFFF and eo2 > c[lk_key]:
                                        c[lk_key] = eo2
                    else:
                        st.clear()
                elif nm in NOP or nm in ("_INL_ENTER", "_INL_EXIT"):
                    pass
                else:
                    st.clear()
            for sb in succs[b]:
                old = in_map[sb]
                if old is None:
                    in_map[sb] = dict(c)
                    if sb not in in_wl:
                        wl.append(sb)
                        in_wl.add(sb)
                elif old:
                    changed = False
                    for k in list(old):
                        if k not in c:
                            del old[k]
                            changed = True
                        elif c[k] < old[k]:
                            old[k] = c[k]
                            changed = True
                    if changed and sb not in in_wl:
                        wl.append(sb)
                        in_wl.add(sb)
        for b in range(1, nb):
            if in_map[b]:
                res[pcs[b_starts[b]]] = in_map[b]
    return res


def _analyze_procs(u, ins, pcs, names, targets, pinfo, use_reg, caching0, lo_, hi_, pord, mutate):
    """Per-procedure analysis: loop-weighted local register allocation, compact frame layout,
    leaf detection, zero-push leaf locals, definite-write init skipping, fast-call ABI,
    and pure tail-call trampoline resolution."""
    n = len(pcs)
    pc_idx = {p: i for i, p in enumerate(pcs)}
    starts = [i for i in range(n) if names[i] == "PROC"]
    ptypes = {p[0]: p[1] for p in u.procs}
    pnout = {p[0]: len(u.types[p[1]][1]) for p in u.procs}
    meta = {}
    can_fast = (caching0 and "PROC" not in mutate and "PRET" not in mutate and "PCALL" not in mutate
                and "LSET" not in mutate and "@NOFAST" not in mutate)
    for si, s in enumerate(starts):
        e = starts[si + 1] if si + 1 < len(starts) else n
        pc = pcs[s]
        nin, cnt = pinfo[pc]
        nout = pnout[pc]
        caching = caching0 and lo_ <= pord[pc] < hi_
        back_ranges = []
        has_call = False
        has_big_jtab = False
        has_loop = False
        n_calls = 0
        uses_r11_op = "@COUNT" in mutate
        for j in range(s + 1, e):
            nm = names[j]
            arg = ins[pcs[j]][1]
            if nm in ("PCALL", "CALLI", "HOST"):
                has_call = True
                n_calls += 1
            elif nm in ("FILL", "MOVE"):
                uses_r11_op = True
            elif nm in ("JMP", "JZ", "JNZ") and arg in pc_idx and pc_idx[arg] <= j:
                has_loop = True
                ti = pc_idx[arg]
                if ti > s:
                    back_ranges.append((ti, j))
            elif nm == "JTAB":
                if len(arg) >= 16:
                    has_big_jtab = True
                lo_i = min(pc_idx[t_] for t_ in arg if t_ in pc_idx)
                if lo_i <= j and lo_i > s:
                    has_loop = True
                    back_ranges.append((lo_i, j))
        plen = e - s
        ldiff = [0] * (plen + 1)
        for a_, b_ in back_ranges:
            ldiff[a_ - s] += 1
            if b_ - s + 1 <= plen:
                ldiff[b_ - s + 1] -= 1
        use = {}
        raw_use = {}
        read_set = set()
        depth = 0
        for j in range(s + 1, e):
            depth += ldiff[j - s]
            nm = names[j]
            if nm == "LGET" or nm == "LSET":
                k = ins[pcs[j]][1]
                w = 1 + (8 * depth if depth else 0) + (4 if has_big_jtab else 0)
                use[k] = use.get(k, 0) + w
                raw_use[k] = raw_use.get(k, 0) + 1
                if nm == "LGET":
                    read_set.add(k)
        # Fast ABI eligibility: ANY proc with nin <= 4 and nout <= 1 when can_fast!
        fast = can_fast and caching and nin <= 4 and nout <= 1
        skip_lsets = False
        if caching and nin >= 1 and "LSET" not in mutate and s + nin < e:
            ok = True
            for k in range(nin):
                idx = s + 1 + k
                if names[idx] != "LSET" or ins[pcs[idx]][1] != nin - 1 - k or pcs[idx] in targets:
                    ok = False
                    break
            skip_lsets = ok
        # Detect Pattern A pure tail-call trampoline: PROC; LSET nin-1..0; <0..4 of LGET/PUSH/PUSH64>; PCALL Q; PRET
        tramp = None
        if fast and skip_lsets and n_calls == 1 and not has_loop and plen <= nin + 7 and "LGET" not in mutate and "PUSH" not in mutate:
            body_s = s + 1 + nin
            if e - body_s >= 2 and names[e - 1] == "PRET" and names[e - 2] == "PCALL":
                q_pc = ins[pcs[e - 2]][1]
                if q_pc != pc and pnout.get(q_pc, -1) == nout and pinfo.get(q_pc, (99, 0))[0] <= 4:
                    if not any(pcs[j] in targets for j in range(body_s, e)):
                        arg_ops = []
                        ok_t = True
                        for j in range(body_s, e - 2):
                            nm_j = names[j]
                            a_j = ins[pcs[j]][1]
                            if nm_j == "LGET" and a_j < nin:
                                arg_ops.append(("param", a_j))
                            elif nm_j == "PUSH":
                                arg_ops.append(("imm32", a_j & M32))
                            elif nm_j == "PUSH64":
                                arg_ops.append(("imm64", a_j & M64))
                            else:
                                ok_t = False
                                break
                        if ok_t and len(arg_ops) == pinfo[q_pc][0]:
                            tramp = (q_pc, arg_ops)
        # Definite-assignment in straight-line entry block (after leading param LSETs)
        def_written = set(range(nin))
        seen_read = set()
        for j in range(s + 1 + (nin if skip_lsets else 0), e):
            if pcs[j] in targets:
                break
            nm = names[j]
            if nm == "LGET":
                seen_read.add(ins[pcs[j]][1])
            elif nm == "LSET":
                k = ins[pcs[j]][1]
                if k not in seen_read:
                    def_written.add(k)
            elif nm in ("JMP", "JZ", "JNZ", "JTAB", "PRET", "TRAP", "RESP"):
                break
        # Detect tail-call-only proc (its single call is a leaf tail call -> locals do not live across a call)
        tail_only = False
        if fast and has_call and n_calls == 1 and not has_loop and not uses_r11_op and plen <= 45 and nin <= 3:
            for j in range(s + 1, e - 1):
                nm_j = names[j]
                if nm_j == "PCALL":
                    arg_j = ins[pcs[j]][1]
                    ok_sig = (arg_j != pc and pnout.get(arg_j, -1) == nout and pinfo.get(arg_j, (99, 0))[0] <= 3)
                    if ok_sig:
                        if j + 1 < e and pcs[j + 1] not in targets and names[j + 1] == "PRET":
                            tail_only = arg_j
                        elif (j + 3 < e and pcs[j + 1] not in targets and names[j + 1] == "LSET"
                              and names[j + 2] == "LGET" and ins[pcs[j + 2]][1] == ins[pcs[j + 1]][1]
                              and pcs[j + 3] not in targets and names[j + 3] == "PRET"):
                            tail_only = arg_j
                    break
        # Only allocate registers / memory slots for locals that are actually READ (read_set)!
        rm = {}
        saved_regs = []
        scratch = SCRATCH
        if caching and use_reg:
            ref_locs = sorted(read_set, key=lambda k: (-use[k], k))
            if not has_call and nin <= 3 and not uses_r11_op and len(ref_locs) > 0:
                # Leaf proc with <= 3 args: R11 is caller-saved (0 push/pop!)
                if len(ref_locs) <= 9:
                    for r_, k in enumerate(ref_locs):
                        rm[k] = LOC_REGS_LEAF9[r_]
                else:
                    top = [k for k in ref_locs if raw_use[k] >= 2 or use[k] >= 8][:8]
                    for r_, k in enumerate(top):
                        rm[k] = LOC_REGS_LEAF8[r_]
                saved_regs = [r_ for r_ in rm.values() if r_ != R11]
                scratch = SCRATCH_3
            elif not has_call and 0 < len(ref_locs) <= 8:
                for r_, k in enumerate(ref_locs):
                    rm[k] = LOC_REGS_8[r_]
                saved_regs = list(rm.values())
            else:
                top = [k for k in ref_locs if raw_use[k] >= 2 or use[k] >= 8][:7]
                if 0 < len(ref_locs) <= 7 and sum(raw_use[k] for k in ref_locs) >= len(ref_locs) + 1:
                    top = ref_locs
                for r_, k in enumerate(top):
                    rm[k] = LOC_REGS_7[r_]
                saved_regs = list(rm.values())
        # Dense memory slots at negative offsets [-8, -16, ..., -fsize] from rsi (hotness-sorted for disp8 & L1D locality!)
        slot = {}
        if caching:
            off = 0
            for k in sorted(read_set, key=lambda k_: (-use[k_], k_)):
                if k not in rm:
                    off += 8
                    slot[k] = -off
            fsize = off
            if fsize > FRAME:
                slot = {k: 8 * k - FRAME for k in read_set if k not in rm}
                fsize = FRAME
        else:
            slot = None
            fsize = FRAME
        zero_regs = [rm[k] for k in rm if k >= nin and k not in def_written]
        if caching:
            zero_mem = [slot[k] for k in slot if k >= nin and k not in def_written]
        else:
            zero_mem = None
        meta[pc] = dict(rm=rm, saved_regs=saved_regs, scratch=scratch, slot=slot, fsize=fsize,
                        has_call=has_call, has_loop=has_loop, n_calls=n_calls, nops=plen,
                        fast=fast, skip_lsets=skip_lsets, tramp=tramp, tramp_id=None,
                        zero_regs=zero_regs, zero_mem=zero_mem, caching=caching)
    # Direct tail-call trampoline validation (single hop -> exact fuel & depth for both leaf and non-leaf targets!)
    for pc, m in meta.items():
        if m["tramp"] is None:
            continue
        q_pc, arg_ops = m["tramp"]
        if q_pc in meta and meta[q_pc]["fast"] and q_pc != pc:
            m["tramp"] = (q_pc, arg_ops)
        else:
            m["tramp"] = None
    return meta


def compile_unit(u, abi, maxh=None, mutate=None, entry_pc=None, emit_ports=None):
    """Return (code, {procedure pc: offset}, relocations, stats). The unit must have passed verify().

    abi "image" emits a start routine for a standalone executable image: ports are
    machine code routines written by emit_ports(asm, unit) under the labels ("port", k).
    """
    a = Asm()
    mutate = mutate or {}
    if maxh is None:
        maxh = core.verify(u)["maxh"]
    ins = B.predecode(u.code)
    types = u.types
    canon = [min(j for j in range(len(types)) if types[j] == types[t]) for t in range(len(types))]
    pinfo = {pc: (len(types[t][0]), len(locs)) for pc, t, locs, ns in u.procs}
    pnout = {pc: len(types[t][1]) for pc, t, locs, ns in u.procs}
    G = u.G
    min_mem_bytes = u.G + u.mem_min * 65536
    max_mem_possible = u.G + min(u.mem_max, core.LIMITS["run_pages"]) * 65536
    if abi == "win64":
        a.raw("53 55 57 56 41 54 41 55 41 56 41 57 48 83 EC 28 48 89 CD 4C 89 C7 4C 89 CE 48 8B 5D 30 48 89 65 08 FF D2 31 C0")
        a.label("exit")
        a.raw("48 89 7D 38 48 83 C4 28 41 5F 41 5E 41 5D 41 5C 5E 5F 5D 5B C3")
    elif abi == "image":
        a.raw("48 83 EC 28 48 BD")
        a.reloc(2)
        a.raw("48 8B 5D 30 48 BF")
        a.reloc(3)
        a.raw("48 BE")
        a.reloc(4)
        a.raw("48 89 65 08")
        a.call(("pc", entry_pc))
        a.raw("31 C0")
        a.label("exit")
        a.raw("89 C1 48 83 E4 F0 48 83 EC 20 48 B8")
        a.reloc(10)
        a.raw("FF 10")
    else:
        a.raw("53 55 41 54 41 55 41 56 41 57 48 83 EC 08 48 89 FD 48 89 F0 48 89 D7 48 89 CE 48 8B 5D 30 48 89 65 08 FF D0 31 C0")
        a.label("exit")
        a.raw("48 89 7D 38 48 83 C4 08 41 5F 41 5E 41 5D 41 5C 5D 5B C3")

    def ea_plain(size, arg):
        a.raw("41 BB")
        a.i32(arg)
        a.raw("4C 01 D8 48 8D 50 %02X 48 3B 55 00" % size)
        a.jcc("a", "t102")

    def fuel():
        a.raw(mutate.get("@FUEL", FUEL))
        a.jcc("s", "t101")

    orig_n_ins = len(ins)
    targets = set(pinfo)
    for op_, arg_, _ln in ins.values():
        nm_ = B.OPS[op_][0]
        if nm_ in ("JMP", "JZ", "JNZ"):
            targets.add(arg_)
        elif nm_ == "JTAB":
            targets.update(arg_)
    caching0 = "@NOFUSE" not in mutate and "@COUNT" not in mutate
    use_reg = caching0 and "LGET" not in mutate and "LSET" not in mutate and "@NOREG" not in mutate
    pcs = sorted(ins)
    names = [B.OPS[ins[p][0]][0] for p in pcs]
    # BLEX-level small-proc inlining (preserves exact fuel and call depth)
    if (caching0 and "@NOINLINE" not in mutate
            and not any(x in mutate for x in ("PROC", "PRET", "PCALL", "LGET", "LSET", "PUSH", "JMP", "CAST_F32"))):
        ins, pcs, names, targets, pinfo, maxh = _inline_blex(u, ins, pcs, names, targets, pinfo, pnout, maxh)
    pc_idx = {p: idx_ for idx_, p in enumerate(pcs)}
    tcount = {}
    for p_ in pinfo:
        tcount[p_] = 1
    for op_, arg_, _ln in ins.values():
        if op_ not in B.OPS:
            continue
        nm_ = B.OPS[op_][0]
        if nm_ in ("JMP", "JZ", "JNZ"):
            tcount[arg_] = tcount.get(arg_, 0) + 1
        elif nm_ == "JTAB":
            for t_ in arg_:
                tcount[t_] = tcount.get(t_, 0) + 1
    n_pcs = len(pcs)
    lts, gts = ["XOR", "SWAP", None, "XOR", "SWAP", "LTU"], ["XOR", "SWAP", None, "XOR", "LTU"]
    pord = {p_: k_ for k_, p_ in enumerate(sorted(pinfo))}
    lo_, hi_ = [int(x_) for x_ in mutate["@RANGE"].split(",")] if "@RANGE" in mutate else (0, len(pord) + 1)
    nosc, noimm, nomem = "@NOSC" in mutate, "@NOIMM" in mutate, "@NOMEM" in mutate
    a.drop_at = int(mutate["@DROPFLUSH"]) if "@DROPFLUSH" in mutate else None
    LAST_FLUSH[:] = [a.flush_pcs]
    meta = _analyze_procs(u, ins, pcs, names, targets, pinfo, use_reg, caching0, lo_, hi_, pord, mutate)
    checked_in = {}
    if (caching0 and "@NOBCE" not in mutate
            and not any(x in mutate for x in ("LD8", "LD32", "LD64", "ST8", "ST32", "ST64", "LSET", "LGET"))):
        checked_in = _analyze_checked(pcs, names, ins, pc_idx, targets, max_mem_possible)
    fast_all = (caching0 and lo_ == 0 and hi_ > len(pord) and "PROC" not in mutate and "PRET" not in mutate
                and "PCALL" not in mutate and "CALLI" not in mutate and "LSET" not in mutate
                and "@NOFAST" not in mutate)
    need_wrap_pcs = None
    if fast_all and abi == "image":
        need_wrap_pcs = {u.procs[e - 1][0] for e in u.table if e} | {u.procs[idx_][0] for _n, idx_ in u.exports}
        if entry_pc is not None:
            need_wrap_pcs.add(entry_pc)
    no_flush_targets = set()
    cold_stubs = []
    jtab_out = []

    vs = VStack(a, bal_guard=("@BALANCE" in mutate))
    caching = caching0
    cur_meta = None
    cur_proc_pc = None
    bal_d = 0

    def is_select(j):
        """Recognize BLEX4 lowering of Wasm select: JZ +3; DROP; JMP +5; SWAP; DROP."""
        if j + 5 >= n_pcs or any(x in mutate for x in ("JZ", "DROP", "JMP", "SWAP")):
            return False
        return (names[j] == "JZ" and ins[pcs[j]][1] == pcs[j + 3]
                and names[j + 1] == "DROP" and names[j + 2] == "JMP" and ins[pcs[j + 2]][1] == pcs[j + 5]
                and names[j + 3] == "SWAP" and names[j + 4] == "DROP"
                and pcs[j + 1] not in targets and pcs[j + 2] not in targets and pcs[j + 4] not in targets
                and tcount.get(pcs[j + 3], 0) == 1)

    def load_fast_args(nin_c):
        """Pop nin_c args from vs.s / [rdi] into ARG_REGS[0..nin_c-1] (caller must flush below nin_c first)."""
        args_v = [None] * nin_c
        from_mem = 0
        for k in range(nin_c - 1, -1, -1):
            if vs.s:
                args_v[k] = vs.s.pop()
            else:
                from_mem += 1
        if from_mem:
            vs.sub_rdi(8 * from_mem)
        reg_moves = {}
        for k in range(from_mem, nin_c):
            v = args_v[k]
            if v[0] == "reg" and ARG_REGS[k] != v[1]:
                reg_moves[ARG_REGS[k]] = v[1]
        fixed_regs = {ARG_REGS[k] for k in range(from_mem, nin_c) if args_v[k][0] == "reg" and args_v[k][1] == ARG_REGS[k]}
        while reg_moves:
            needed = set(reg_moves.values())
            ready = [d for d in reg_moves if d not in needed]
            if ready:
                d = ready[0]
                src = reg_moves.pop(d)
                a.mov_rr(1, d, src)
                fixed_regs.add(d)
            else:
                free = [r for r in SCRATCH if r not in reg_moves and r not in needed and r not in fixed_regs]
                d = next(iter(reg_moves))
                if free:
                    t = free[0]
                    a.mov_rr(1, t, d)
                    for k2 in list(reg_moves):
                        if reg_moves[k2] == d:
                            reg_moves[k2] = t
                else:
                    a.push_r(d)
                    cur_d = d
                    while True:
                        s_ = reg_moves.pop(cur_d)
                        if s_ == d:
                            a.pop_r(cur_d)
                            fixed_regs.add(cur_d)
                            break
                        a.mov_rr(1, cur_d, s_)
                        fixed_regs.add(cur_d)
                        cur_d = s_
        for k in range(from_mem):
            a.ld_mem(ARG_REGS[k], RDI, 8 * k, 8)
        for k in range(from_mem, nin_c):
            v = args_v[k]
            if v[0] != "reg":
                vs.move_v_to(v, ARG_REGS[k])

    def emit_tramp_shuffle(arg_ops):
        """Shuffle incoming ARG_REGS according to arg_ops [('param', idx) | ('imm32'|'imm64', val)]."""
        reg_moves = {}
        fixed_regs = set()
        for k, op_ in enumerate(arg_ops):
            if op_[0] == "param":
                src = ARG_REGS[op_[1]]
                dst = ARG_REGS[k]
                if src == dst:
                    fixed_regs.add(dst)
                else:
                    reg_moves[dst] = src
        while reg_moves:
            needed = set(reg_moves.values())
            ready = [d for d in reg_moves if d not in needed]
            if ready:
                d = ready[0]
                a.mov_rr(1, d, reg_moves.pop(d))
                fixed_regs.add(d)
            else:
                free = [r for r in SCRATCH if r not in reg_moves and r not in needed and r not in fixed_regs]
                d = next(iter(reg_moves))
                if free:
                    t = free[0]
                    a.mov_rr(1, t, d)
                    for k2 in list(reg_moves):
                        if reg_moves[k2] == d:
                            reg_moves[k2] = t
                else:
                    a.push_r(d)
                    cur_d = d
                    while True:
                        s_ = reg_moves.pop(cur_d)
                        if s_ == d:
                            a.pop_r(cur_d)
                            fixed_regs.add(cur_d)
                            break
                        a.mov_rr(1, cur_d, s_)
                        fixed_regs.add(cur_d)
                        cur_d = s_
        for k, op_ in enumerate(arg_ops):
            if op_[0] != "param":
                a.mov_ri(ARG_REGS[k], op_[1], op_[0] == "imm64")

    def signed_compare(i):
        nm = names[i]
        if nm not in ("PUSH", "PUSH64") or ins[pcs[i]][1] != (K64 if nm == "PUSH64" else K32):
            return None
        for pat, cc in ((lts, "l"), (gts, "g")):
            n = len(pat) + 1
            seq = names[i + 1:i + n]
            if len(seq) != n - 1 or any(x != y for x, y in zip(seq, pat) if y is not None):
                continue
            if seq[2] != nm or ins[pcs[i + 3]][1] != ins[pcs[i]][1]:
                continue
            if any(pcs[i + j] in targets for j in range(1, n)) or any(x in mutate for x in seq) or nm in mutate:
                continue
            return (1 if nm == "PUSH64" else 0), cc, n
        return None

    def emit_cmp_operands(w, lv, rv, cc, extra_avoid=()):
        """Emit cmp for (lv, rv) and return effective condition code cc."""
        if lv[0] in ("imm32", "imm64") and rv[0] not in ("imm32", "imm64"):
            lv, rv = rv, lv
            cc = CC_SWAP[cc]
        elif (lv[0] == "loc" and lv[1] not in vs.rm
              and (rv[0] == "reg" or (rv[0] == "loc" and rv[1] in vs.rm))):
            lv, rv = rv, lv
            cc = CC_SWAP[cc]
        avoid_r = ((rv[1],) if rv[0] == "reg" else ()) + extra_avoid
        lr, _ = vs.materialize(lv, avoid=avoid_r)
        if rv[0] == "imm32":
            if rv[1] == 0 and cc in ("e", "ne", "l", "ge", "le", "g"):
                a.alu_rr(0, "TEST", lr, lr)
            else:
                a.alu_ri(0, "CMP", lr, rv[1])
        elif rv[0] == "imm64":
            if rv[1] == 0 and cc in ("e", "ne", "l", "ge", "le", "g"):
                a.alu_rr(1, "TEST", lr, lr)
            elif fits_i32(s64(rv[1])):
                a.alu_ri(1, "CMP", lr, rv[1])
            else:
                rr, _ = vs.materialize(rv, avoid=(lr,) + extra_avoid)
                a.alu_rr(1, "CMP", lr, rr)
        elif rv[0] == "loc" and rv[1] not in vs.rm:
            a.alu_rm(w, "CMP", lr, RSI, vs.slot[rv[1]])
        else:
            rr, _ = vs.materialize(rv, avoid=(lr,) + extra_avoid)
            a.alu_rr(w, "CMP", lr, rr)
        return cc

    def check_branch_after(next_i, cc):
        """Look ahead at next_i for optional EQZ + JZ/JNZ. Returns (consume_count, target_pc, final_cc, br_pc) or None."""
        j = next_i
        inv = False
        if j < n_pcs and pcs[j] not in targets and names[j] == "EQZ" and "EQZ" not in mutate:
            if j + 1 < n_pcs and pcs[j + 1] not in targets and names[j + 1] in ("JZ", "JNZ") and names[j + 1] not in mutate:
                inv = True
                j += 1
        if j < n_pcs and pcs[j] not in targets and names[j] in ("JZ", "JNZ") and names[j] not in mutate:
            # Don't steal JZ when it is a branchless SELECT pattern!
            if not inv and is_select(j):
                return None
            if names[j] == "JZ":
                inv = not inv
            fcc = CC_INV[cc] if inv else cc
            return (j - next_i + 1), ins[pcs[j]][1], fcc, pcs[j]
        return None

    def emit_cmp_result(w, lv, rv, cc, next_i):
        # 1. Check for fused CMP + [EQZ] + SELECT (branchless cmov!)
        sel_j, sel_inv = next_i, False
        if sel_j < n_pcs and pcs[sel_j] not in targets and names[sel_j] == "EQZ" and "EQZ" not in mutate:
            if sel_j + 1 < n_pcs and pcs[sel_j + 1] not in targets and is_select(sel_j + 1):
                sel_inv = True
                sel_j += 1
        if sel_j < n_pcs and pcs[sel_j] not in targets and is_select(sel_j) and len(vs.scratch) == 4:
            # Check register budget: only fuse directly if lv/rv won't exhaust scratch regs alongside dst & alt
            need_cmp = sum(1 for x in (lv, rv) if x[0] == "reg" or (x[0] == "loc" and x[1] not in vs.rm))
            if need_cmp <= 2:
                cmp_regs = tuple(x[1] for x in (lv, rv) if x[0] == "reg")
                vf = vs.pop_v(avoid=cmp_regs)
                vf_r = (vf[1],) if vf[0] == "reg" else ()
                vt = vs.pop_v(avoid=cmp_regs + vf_r)
                vt_r = (vt[1],) if vt[0] == "reg" else ()
                if len(set(cmp_regs) | set(vf_r) | set(vt_r)) <= 2:
                    dst = vs.materialize_writable(vt, avoid=cmp_regs + vf_r)
                    alt, _ = vs.materialize(vf, avoid=(dst,) + cmp_regs)
                    fcc = CC_INV[cc] if sel_inv else cc
                    fcc = emit_cmp_operands(w, lv, rv, fcc, extra_avoid=(dst, alt))
                    a.cmov(CC_INV[fcc], dst, alt)
                    vs.s.append(("reg", dst))
                    if tcount.get(pcs[sel_j + 5], 0) == 1:
                        no_flush_targets.add(pcs[sel_j + 5])
                    return (sel_j - next_i) + 5
                # Push back if too many regs
                vs.s.append(vt)
                vs.s.append(vf)
        # 2. Check for fused CMP + [EQZ] + JZ/JNZ
        br = check_branch_after(next_i, cc)
        if br is not None:
            consume, tgt, fcc, br_pc = br
            avoid = tuple(x[1] for x in (lv, rv) if x[0] == "reg")
            if vs.s:
                _flush_avoiding(avoid)
            if pc_idx[tgt] <= pc_idx[br_pc]:
                fuel()
            fcc = emit_cmp_operands(w, lv, rv, fcc)
            a.jcc(fcc, ("pc", tgt))
            return consume
        # 3. Check for CMP + EQZ (materialized negated boolean!)
        extra_eqz = 0
        if next_i < n_pcs and pcs[next_i] not in targets and names[next_i] == "EQZ" and "EQZ" not in mutate:
            cc = CC_INV[cc]
            extra_eqz = 1
        # Materialize boolean 0/1: pick dst BEFORE cmp so alloc_reg cannot clobber flags!
        if lv[0] == "reg":
            dst = lv[1]
            cc = emit_cmp_operands(w, lv, rv, cc)
        elif rv[0] == "reg":
            dst = rv[1]
            cc = emit_cmp_operands(w, lv, rv, cc)
        else:
            dst = vs.alloc_reg()
            cc = emit_cmp_operands(w, lv, rv, cc, extra_avoid=(dst,))
        a.setcc(cc, dst)
        vs.s.append(("reg", dst))
        return extra_eqz

    def _flush_avoiding(avoid):
        if not vs.s:
            return
        vs.flush(keep=0, avoid=avoid)

    def bb_max_load_end(start_j, lk):
        """Look ahead in the current pure-read basic block (up to first ST) for larger offsets on local lk."""
        mx = -1
        lim = min(n_pcs, start_j + 24)
        j = start_j
        while j < lim:
            p_j = pcs[j]
            if p_j in targets:
                break
            nm_j = names[j]
            if nm_j in ("JMP", "JZ", "JNZ", "JTAB", "PRET", "TRAP", "RESP",
                        "PCALL", "CALLI", "HOST", "MGROW", "FILL", "MOVE",
                        "ST8", "ST32", "ST64",
                        "DIVU", "REMU", "DIVS", "REMS", "DIVS64", "REMS64") or "TRUNC" in nm_j:
                break
            if nm_j == "LSET" and ins[p_j][1] == lk:
                break
            if nm_j == "LGET" and ins[p_j][1] == lk and j + 1 < lim and pcs[j + 1] not in targets:
                nm_n = names[j + 1]
                if nm_n in LD:
                    eo = ins[pcs[j + 1]][1] + LD[nm_n][0]
                    if eo <= 0x7FFFFFFF and eo > mx:
                        mx = eo
                elif (nm_n == "DUP" and j + 4 < lim and pcs[j + 2] not in targets
                      and pcs[j + 3] not in targets and pcs[j + 4] not in targets
                      and names[j + 2] == "LD8" and names[j + 3] == "SWAP" and names[j + 4] == "LD8"
                      and ins[pcs[j + 4]][1] == ins[pcs[j + 2]][1] + 1):
                    eo = ins[pcs[j + 2]][1] + 2
                    if eo <= 0x7FFFFFFF and eo > mx:
                        mx = eo
                elif (nm_n in ("PUSH", "PUSH64", "LGET") and j + 2 < lim
                      and pcs[j + 2] not in targets and names[j + 2] in ST):
                    eo = ins[pcs[j + 2]][1] + ST[names[j + 2]][0]
                    if eo <= 0x7FFFFFFF and eo > mx:
                        mx = eo
                elif (max_mem_possible <= 0x40000000 and nm_n == "PUSH" and j + 3 < lim
                      and pcs[j + 2] not in targets and pcs[j + 3] not in targets
                      and names[j + 2] == "ADD" and names[j + 3] in LD):
                    c_o = ins[pcs[j + 1]][1] & M32
                    if 0 <= c_o <= 0x10000000:
                        eo = c_o + ins[pcs[j + 3]][1] + LD[names[j + 3]][0]
                        if eo <= 0x7FFFFFFF and eo > mx:
                            mx = eo
            elif (max_mem_possible <= 0x40000000 and nm_j == "PUSH" and j + 3 < lim
                  and pcs[j + 1] not in targets and pcs[j + 2] not in targets and pcs[j + 3] not in targets
                  and names[j + 1] == "LGET" and ins[pcs[j + 1]][1] == lk
                  and names[j + 2] == "ADD" and names[j + 3] in LD):
                c_o = ins[p_j][1] & M32
                if 0 <= c_o <= 0x10000000:
                    eo = c_o + ins[pcs[j + 3]][1] + LD[names[j + 3]][0]
                    if eo <= 0x7FFFFFFF and eo > mx:
                        mx = eo
            j += 1
        return mx

    def emit_ea_and_access(addr_v, arg, size, is_store, val_v=None, dst_reg=None, pre_end=-1):
        """Emit bounds-checked (or statically-elided / BB-elided / Zero-LEA cold-stub) memory load or store."""
        bsize = abs(size)
        if addr_v[0] == "loc_off" and addr_v[2] + arg + bsize <= 0x7FFFFFFF:
            arg = addr_v[2] + arg
            addr_v = ("loc", addr_v[1])
        elif addr_v[0] == "loc_off_raw":
            lk_r, off_c = addr_v[1], addr_v[2]
            if ("loc", lk_r) in vs.checked and off_c + arg + bsize <= 0x7FFFFFFF:
                arg = off_c + arg
                addr_v = ("loc", lk_r)
            elif (max_mem_possible <= 0x40000000 and off_c + arg + bsize <= 0x7FFFFFFF
                  and lk_r in vs.rm and "@NOBCE" not in mutate
                  and (not is_store
                       or val_v[0] == "reg"
                       or (val_v[0] == "loc" and val_v[1] in vs.rm)
                       or (val_v[0] in ("imm32", "imm64") and (bsize < 8 or fits_i32(s64(val_v[1])))))):
                # Zero-LEA hot path: 64-bit check [rk + off_c + arg + bsize] <= mem_bytes ensures no 32-bit wrap.
                # Rare wraparound cases (rk >= 2^32 - off_c) branch out-of-line to cold_stubs at end of .text.
                base_r = vs.rm[lk_r]
                avoid_val = (val_v[1],) if (is_store and val_v[0] == "reg") else ()
                tmp = vs.alloc_reg(avoid=(base_r,) + avoid_val)
                cold_lbl, back_lbl = a.new(), a.new()
                a.lea_disp(1, tmp, base_r, off_c + arg + bsize)
                a.alu_rm(1, "CMP", tmp, RBP, 0)
                a.jcc("a", cold_lbl)
                if not is_store:
                    dr = dst_reg if dst_reg is not None else tmp
                    if dr in vs.reg_origin:
                        del vs.reg_origin[dr]
                    a.ld_sib(dr, RBX, base_r, off_c + arg, size)
                    cold_stubs.append(("access", cold_lbl, back_lbl, base_r, tmp, off_c, arg, size, False, dr, None))
                    a.label(back_lbl)
                    return dr
                else:
                    if val_v[0] in ("imm32", "imm64"):
                        a.st_sib_i(RBX, base_r, off_c + arg, val_v[1], size)
                        st_info = ("imm", val_v[1])
                    else:
                        vr = val_v[1] if val_v[0] == "reg" else vs.rm[val_v[1]]
                        a.st_sib_r(RBX, base_r, off_c + arg, vr, size)
                        st_info = ("reg", vr)
                    cold_stubs.append(("access", cold_lbl, back_lbl, base_r, tmp, off_c, arg, size, True, None, st_info))
                    a.label(back_lbl)
                    return None
        # Case 1: Constant address!
        if addr_v[0] == "imm32":
            eff = addr_v[1] + arg
            if eff + bsize <= min_mem_bytes:
                # Statically checked in-bounds (globals & initial static data)
                if eff <= 0x7FFFFFFF:
                    if not is_store:
                        dr = dst_reg if dst_reg is not None else vs.alloc_reg()
                        a.ld_mem(dr, RBX, eff, size)
                        return dr
                    else:
                        if val_v[0] in ("imm32", "imm64") and (bsize < 8 or fits_i32(s64(val_v[1]))):
                            a.st_mem_i(RBX, eff, val_v[1], size)
                        else:
                            vr, _ = vs.materialize(val_v)
                            a.st_mem_r(RBX, eff, vr, size)
                        return None
            # Constant address that might be out of bounds or > 2GB: materialize into reg
        avoid_val = (val_v[1],) if (is_store and val_v[0] == "reg") else ()
        # Check if addr_v is a scratch reg derived from ("loc_off", lk, off_c) where ("loc", lk) was ALREADY bounds-checked!
        # Since max_mem_possible <= 0x20000040 (512 MB), a checked local lk cannot wrap 32-bit when adding 0 <= off_c <= 0x10000000.
        orig_tag = vs.reg_origin.get(addr_v[1]) if addr_v[0] == "reg" else None
        base_r, _ = vs.materialize(addr_v, avoid=avoid_val)
        end_off = arg + bsize
        if end_off <= 0x7FFFFFFF:
            bkey = addr_v if addr_v[0] == "loc" else orig_tag
            ok_bce = False
            if bkey is not None and vs.checked.get(bkey, -1) >= end_off:
                ok_bce = True
            elif (orig_tag is not None and orig_tag[0] == "loc_off"
                  and max_mem_possible <= 0x40000000 and 0 <= orig_tag[2] <= 0x10000000
                  and vs.checked.get(("loc", orig_tag[1]), -1) >= orig_tag[2] + end_off):
                ok_bce = True
            if not ok_bce:
                chk_off = pre_end if (not is_store and addr_v[0] == "loc" and pre_end > end_off and pre_end <= 0x7FFFFFFF) else end_off
                tmp = vs.alloc_reg(avoid=(base_r,) + avoid_val)
                a.lea_disp(1, tmp, base_r, chk_off)
                a.alu_rm(1, "CMP", tmp, RBP, 0)
                a.jcc("a", "t102")
                if bkey is not None:
                    vs.checked[bkey] = max(vs.checked.get(bkey, -1), chk_off)
            if not is_store:
                dr = dst_reg if dst_reg is not None else (base_r if addr_v[0] == "reg" else vs.alloc_reg(avoid=(base_r,)))
                if dr in vs.reg_origin:
                    del vs.reg_origin[dr]
                a.ld_sib(dr, RBX, base_r, arg, size)
                return dr
            else:
                if val_v[0] in ("imm32", "imm64") and (bsize < 8 or fits_i32(s64(val_v[1]))):
                    a.st_sib_i(RBX, base_r, arg, val_v[1], size)
                else:
                    vr, _ = vs.materialize(val_v, avoid=(base_r,))
                    a.st_sib_r(RBX, base_r, arg, vr, size)
                return None
        else:
            # Rare huge offset (> 0x7FFFFFFF): exact 64-bit add + bounds check
            ea_r = vs.alloc_reg(avoid=(base_r,) + avoid_val)
            a.mov_ri(ea_r, arg, False)
            a.alu_rr(1, "ADD", ea_r, base_r)
            tmp = vs.alloc_reg(avoid=(ea_r,) + avoid_val)
            a.lea_disp(1, tmp, ea_r, bsize)
            a.alu_rm(1, "CMP", tmp, RBP, 0)
            a.jcc("a", "t102")
            if not is_store:
                dr = dst_reg if dst_reg is not None else ea_r
                a.ld_sib(dr, RBX, ea_r, 0, size)
                return dr
            else:
                vr, _ = vs.materialize(val_v, avoid=(ea_r,))
                a.st_sib_r(RBX, ea_r, 0, vr, size)
                return None

    def emit_ea_checked_only(addr_v, arg, size, extra_avoid=()):
        """Bounds-check addr_v + arg (size bytes) and return ('abs', None, eff) or ('sib', base_r, disp)."""
        if addr_v[0] == "loc_off" and addr_v[2] + arg + size <= 0x7FFFFFFF:
            arg = addr_v[2] + arg
            addr_v = ("loc", addr_v[1])
        elif addr_v[0] == "loc_off_raw" and ("loc", addr_v[1]) in vs.checked and addr_v[2] + arg + size <= 0x7FFFFFFF:
            arg = addr_v[2] + arg
            addr_v = ("loc", addr_v[1])
        if addr_v[0] == "imm32":
            eff = addr_v[1] + arg
            if eff + size <= min_mem_bytes and eff <= 0x7FFFFFFF:
                return ("abs", None, eff)
        orig_tag = vs.reg_origin.get(addr_v[1]) if addr_v[0] == "reg" else None
        base_r, _ = vs.materialize(addr_v, avoid=extra_avoid)
        end_off = arg + size
        if end_off <= 0x7FFFFFFF:
            bkey = addr_v if addr_v[0] == "loc" else orig_tag
            ok_bce = False
            if bkey is not None and vs.checked.get(bkey, -1) >= end_off:
                ok_bce = True
            elif (orig_tag is not None and orig_tag[0] == "loc_off"
                  and max_mem_possible <= 0x40000000 and 0 <= orig_tag[2] <= 0x10000000
                  and vs.checked.get(("loc", orig_tag[1]), -1) >= orig_tag[2] + end_off):
                ok_bce = True
            if not ok_bce:
                tmp = vs.alloc_reg(avoid=(base_r,) + extra_avoid)
                a.lea_disp(1, tmp, base_r, end_off)
                a.alu_rm(1, "CMP", tmp, RBP, 0)
                a.jcc("a", "t102")
                if bkey is not None:
                    vs.checked[bkey] = max(vs.checked.get(bkey, -1), end_off)
            return ("sib", base_r, arg)
        return None

    skip_n = 0
    stack_chk_span = None
    for i, pc in enumerate(pcs):
        op, arg, ln = ins[pc]
        name = names[i]
        if skip_n:
            a.cur_pc = pc
            if name != "PROC":
                a.label(("pc", pc))
            skip_n -= 1
            continue
        if pc in targets and pc not in no_flush_targets:
            vs.flush()
            vs.reg_origin.clear()
            cin = checked_in.get(pc)
            if cin and caching:
                vs.checked = dict(cin)
            else:
                vs.checked.clear()
        a.cur_pc = pc
        if name != "PROC":
            a.label(("pc", pc))
        if name == "_INL_ENTER":
            fuel()
            if arg:
                a.raw("83 6D 10 01")
                a.jcc("s", "t110")
            else:
                a.raw("83 7D 10 00")
                a.jcc("le", "t110")
            continue
        if name == "_INL_EXIT":
            a.raw("FF 45 10")
            continue
        if name == "PROC":
            if stack_chk_span is not None and not vs.rdi_added:
                a.dead.append(stack_chk_span)
            stack_chk_span = None
            cur_proc_pc = pc
            cur_meta = meta[pc]
            caching = cur_meta["caching"]
            vs.reset_proc(cur_meta["rm"], cur_meta["slot"], cur_meta["scratch"])
            vs.rdi_added = False
            nin, cnt = pinfo[pc]
            nout = pnout[pc]
            rm = cur_meta["rm"]
            fsize = cur_meta["fsize"]
            has_call = cur_meta["has_call"]
            fast = cur_meta["fast"]
            saved_regs = cur_meta["saved_regs"]
            if fast and (nin > 0 or nout > 0) and (need_wrap_pcs is None or pc in need_wrap_pcs):
                a.label(("pc", pc))
                wstart = len(a.b)
                if nin > 0:
                    a.alu_ri(1, "SUB", RDI, 8 * nin)
                    for k in range(nin):
                        a.ld_mem(ARG_REGS[k], RDI, 8 * k, 8)
                if nout == 1:
                    a.call(("fast", pc))
                    a.st_mem_r(RDI, 0, RAX, 8)
                    a.alu_ri(1, "ADD", RDI, 8)
                    a.b.append(0xC3)
                assert len(a.b) - wstart == WRAP_LEN[(nin, nout)]
                a.label(("fast", pc))
            else:
                a.label(("pc", pc))
                if fast:
                    a.label(("fast", pc))
            if "@COUNT" in mutate:
                a.b += b"\x49\xBB"
                a.reloc(5)
                a.b += b"\x49\xFF\x83" + struct.pack("<I", 8 * op)
            if name in mutate:
                a.raw(mutate[name])
                continue
            # Pattern A pure tail-call trampoline: exact fuel + depth check, zero push/pop, zero stack-limit check
            if cur_meta["tramp"] is not None:
                q_pc, arg_ops = cur_meta["tramp"]
                fuel()
                if not meta[q_pc]["has_call"]:
                    a.raw("83 7D 10 00")
                    a.jcc("le", "t110")
                    emit_tramp_shuffle(arg_ops)
                    a.jmp(("fast", q_pc))
                else:
                    a.raw("83 6D 10 01")
                    a.jcc("s", "t110")
                    emit_tramp_shuffle(arg_ops)
                    a.call(("fast", q_pc))
                    a.raw("FF 45 10 C3")
                skip_n = cur_meta["nops"] - 1
                continue
            for r_ in saved_regs:
                a.push_r(r_)
            if fsize:
                a.alu_ri(1, "ADD", RSI, fsize)
            if fast:
                if cur_meta["skip_lsets"]:
                    for k in range(nin):
                        if k in rm:
                            a.mov_rr(1, rm[k], ARG_REGS[k])
                        elif cur_meta["slot"] is not None and k in cur_meta["slot"]:
                            a.st_mem_r(RSI, cur_meta["slot"][k], ARG_REGS[k], 8)
                    skip_n = nin
                elif nin > 0:
                    for k in range(nin):
                        a.st_mem_r(RDI, 8 * k, ARG_REGS[k], 8)
                    vs.add_rdi(8 * nin)
            elif cur_meta["skip_lsets"]:
                # Batch-load all incoming stack args in one SUB RDI (huge win for nin >= 5!)
                vs.sub_rdi(8 * nin)
                for k in range(nin):
                    if k in rm:
                        a.ld_mem(rm[k], RDI, 8 * k, 8)
                    elif cur_meta["slot"] is not None and k in cur_meta["slot"]:
                        a.ld_mem(RAX, RDI, 8 * k, 8)
                        a.st_mem_r(RSI, cur_meta["slot"][k], RAX, 8)
                skip_n = nin
            # Zero only locals that may be read before write
            if caching:
                for r_ in cur_meta["zero_regs"]:
                    a.mov_ri(r_, 0, False)
                zm = cur_meta["zero_mem"]
                if zm:
                    a.mov_ri(RAX, 0, False)
                    for off_ in zm:
                        a.st_mem_r(RSI, off_, RAX, 8)
            else:
                if cnt:
                    a.raw("31 C0 48 8D 96")
                    a.i32(8 * nin - FRAME)
                    a.raw("B9")
                    a.i32(cnt)
                    top = a.new()
                    a.label(top)
                    a.raw("48 89 02 48 83 C2 08 FF C9")
                    a.jcc("ne", top)
            if abi != "image":
                a.raw("C7 45 40")
                a.i32(pc)
            fuel()
            if has_call or not caching:
                a.raw("83 6D 10 01")
                a.jcc("s", "t110")
            else:
                a.raw("83 7D 10 00")
                a.jcc("le", "t110")
            if "@STACK" not in mutate:
                sc0 = len(a.b)
                a.lea_disp(1, RAX, RDI, 8 * (maxh.get(pc, 0) + 2))
                a.alu_rm(1, "CMP", RAX, RBP, 0x58)
                a.jcc("a", "t111")
                if caching and "@BALANCE" not in mutate:
                    stack_chk_span = (sc0, len(a.b))
            if "@BALANCE" in mutate:
                a.raw("57")
                bal_d = 0 if fast else (8 * nout if cur_meta["skip_lsets"] else 8 * (nout - nin))
            continue

        sc = signed_compare(i) if caching and not nosc else None
        if "@COUNT" in mutate:
            a.b += b"\x49\xBB"
            a.reloc(5)
            a.b += b"\x49\xFF\x83" + struct.pack("<I", 8 * (300 if sc is not None else op))

        # -------- Plain (uncached) / mutated fallback --------
        if not caching or name in mutate:
            vs.rdi_added = True
            vs.flush()
            if name in mutate:
                a.raw(mutate[name])
            elif name == "JTAB":
                if any(pc_idx[t] <= i for t in arg):
                    fuel()
                a.raw(POP_A + "48 3D")
                a.i32(len(arg) - 1)
                a.jcc("ae", ("pc", arg[-1]))
                a.raw("48 8D 15 09 00 00 00 48 63 04 82 48 01 D0 FF E0")
                base = len(a.b)
                for t in arg[:-1]:
                    a.tab32(base, ("pc", t))
            elif name in BIN:
                a.raw(POP_C + POP_A + BIN[name] + PUSH_A)
            elif name in UN:
                a.raw(POP_A + UN[name] + PUSH_A)
            elif name in NOP:
                pass
            elif name == "LGET":
                a.raw("48 8B 86")
                a.i32(8 * arg - FRAME)
                a.raw(PUSH_A)
            elif name == "LSET":
                a.raw(POP_A + "48 89 86")
                a.i32(8 * arg - FRAME)
            elif name == "PUSH":
                a.raw("B8")
                a.i32(arg)
                a.raw(PUSH_A)
            elif name == "PUSH64":
                a.raw("48 B8")
                a.i64(arg)
                a.raw(PUSH_A)
            elif name == "DROP":
                a.raw("48 83 EF 08")
            elif name == "DUP":
                a.raw("48 8B 47 F8" + PUSH_A)
            elif name == "SWAP":
                a.raw("48 8B 47 F8 48 8B 4F F0 48 89 4F F8 48 89 47 F0")
            elif name == "JMP":
                if pc_idx[arg] <= i:
                    fuel()
                a.jmp(("pc", arg))
            elif name in ("JZ", "JNZ"):
                if pc_idx[arg] <= i:
                    fuel()
                a.raw(POP_A + "48 85 C0")
                a.jcc("e" if name == "JZ" else "ne", ("pc", arg))
            elif name in LD:
                a.raw(POP_A)
                ea_plain(LD[name][0], arg)
                a.raw(LD[name][1] + PUSH_A)
            elif name in ST:
                a.raw(POP_C + POP_A)
                ea_plain(ST[name][0], arg)
                a.raw(ST[name][1])
            elif name == "PRET":
                if "@BALANCE" in mutate:
                    a.raw("59 48 81 C1 " + " ".join("%02X" % b_ for b_ in struct.pack("<i", bal_d)) + " 48 39 F9")
                    a.jcc("ne", "t118")
                a.raw("48 81 EE")
                a.i32(FRAME)
                a.raw("FF 45 10 C3")
            elif name == "PCALL":
                a.call(("pc", arg))
            elif name == "CALLI":
                a.raw(POP_A + "48 3D")
                a.i32(len(u.table))
                a.jcc("ae", "t113")
                a.raw("48 BA")
                a.reloc(0)
                a.raw("48 C1 E0 04 48 01 D0 48 8B 08 48 85 C9")
                a.jcc("e", "t113")
                a.raw("48 8B 50 08 48 81 FA")
                a.i32(canon[arg])
                a.jcc("ne", "t114")
                a.raw("FF D1")
            elif name == "HOST":
                nin_h, nout_h = len(types[u.ports[arg][1]][0]), len(types[u.ports[arg][1]][1])
                for r_ in HOST_VOL:
                    a.push_r(r_)
                a.raw("48 81 EF")
                a.i32(8 * nin_h)
                if abi == "image":
                    a.call(("port", arg))
                    a.raw("48 81 C7")
                    a.i32(8 * nout_h)
                    for r_ in reversed(HOST_VOL):
                        a.pop_r(r_)
                    continue
                if abi == "win64":
                    a.raw("B9")
                    a.i32(arg)
                    a.raw("48 89 FA")
                else:
                    a.raw("48 89 7D 60 48 89 75 68 48 89 FE BF")
                    a.i32(arg)
                a.raw("49 89 E2 48 83 E4 F0 48 83 EC 30 4C 89 54 24 20 48 B8")
                a.reloc(1)
                a.raw("FF D0 48 8B 64 24 20")
                if abi != "win64":
                    a.raw("48 8B 7D 60 48 8B 75 68")
                a.raw("48 83 7D 28 00")
                a.jcc("ne", "tdyn")
                a.raw("48 81 C7")
                a.i32(8 * nout_h)
                for r_ in reversed(HOST_VOL):
                    a.pop_r(r_)
            elif name in ("DIVU", "REMU"):
                a.raw(POP_C + POP_A + "48 85 C9")
                a.jcc("e", "t106")
                a.raw("31 D2 48 F7 F1" + (" 48 89 D0" if name == "REMU" else "") + PUSH_A)
            elif name in ("DIVS", "REMS", "DIVS64", "REMS64"):
                w = "48 " if name.endswith("64") else ""
                go, done = a.new(), a.new()
                a.raw(POP_C + POP_A + w + "85 C9")
                a.jcc("e", "t106")
                a.raw(w + "83 F9 FF")
                a.jcc("ne", go)
                if name.startswith("DIV"):
                    a.raw("48 BA 00 00 00 00 00 00 00 80 48 39 D0" if w else "3D 00 00 00 80")
                    a.jcc("e", "t112")
                else:
                    a.raw("31 C0")
                    a.jmp(done)
                a.label(go)
                a.raw((w + "99 " + w + "F7 F9") + ((" " + w + "89 D0") if name.startswith("REM") else ""))
                a.label(done)
                a.raw(PUSH_A)
            elif name in ("CLZ", "CTZ", "CLZ64", "CTZ64"):
                w = "48 " if name.endswith("64") else ""
                go, done = a.new(), a.new()
                a.raw(POP_A + w + "85 C0")
                a.jcc("ne", go)
                a.raw("B8 40 00 00 00" if w else "B8 20 00 00 00")
                a.jmp(done)
                a.label(go)
                if name.startswith("CLZ"):
                    a.raw(w + "0F BD C0 " + w + ("83 F0 3F" if w else "83 F0 1F"))
                else:
                    a.raw(w + "0F BC C0")
                a.label(done)
                a.raw(PUSH_A)
            elif name == "MSIZE":
                a.raw("8B 45 18" + PUSH_A)
            elif name == "MGROW":
                fail, done = a.new(), a.new()
                a.raw(POP_A + "8B 4D 18 48 8D 14 01 48 3B 55 20")
                a.jcc("a", fail)
                a.raw("89 55 18 48 C1 E0 10 48 01 45 00 89 C8")
                a.jmp(done)
                a.label(fail)
                a.raw("B8 FF FF FF FF")
                a.label(done)
                a.raw(PUSH_A)
            elif name == "FILL":
                top, done = a.new(), a.new()
                a.raw(POP_C + POP_D + POP_A + "48 05")
                a.i32(G)
                a.raw("4C 8D 1C 08 4C 3B 5D 00")
                a.jcc("a", "t102")
                a.raw("48 01 D8 48 85 C9")
                a.jcc("e", done)
                a.label(top)
                a.raw("88 10 48 FF C0 48 FF C9")
                a.jcc("ne", top)
                a.label(done)
            elif name == "MOVE":
                fwd, back, done = a.new(), a.new(), a.new()
                a.raw(POP_C + POP_D + POP_A + "48 05")
                a.i32(G)
                a.raw("48 81 C2")
                a.i32(G)
                a.raw("4C 8D 1C 08 4C 3B 5D 00")
                a.jcc("a", "t102")
                a.raw("4C 8D 1C 0A 4C 3B 5D 00")
                a.jcc("a", "t102")
                a.raw("48 01 D8 48 01 DA 48 85 C9")
                a.jcc("e", done)
                a.raw("48 39 D0")
                a.jcc("a", back)
                a.label(fwd)
                a.raw("44 8A 1A 44 88 18 48 FF C0 48 FF C2 48 FF C9")
                a.jcc("ne", fwd)
                a.jmp(done)
                a.label(back)
                a.raw("44 8A 5C 0A FF 44 88 5C 08 FF 48 FF C9")
                a.jcc("ne", back)
                a.label(done)
            elif name == "TRAP":
                a.jmp("t115")
            elif name == "RESP":
                a.jmp("t105")
            elif name in B.FLOAT_OPS:
                emit_float(a, name)
            else:
                raise KeyError("no template for " + name)
            continue

        # ================ OPTIMIZED VIRTUAL-STACK CODEGEN ================
        if sc is not None:
            w_sc, cc_sc, n_sc = sc
            rv = vs.pop_v()
            lv = vs.pop_v(avoid=(rv[1],) if rv[0] == "reg" else ())
            if lv[0] in ("imm32", "imm64") and rv[0] in ("imm32", "imm64"):
                x_ = s64(lv[1]) if w_sc else s32(lv[1])
                y_ = s64(rv[1]) if w_sc else s32(rv[1])
                res_b = 1 if ((x_ < y_) if cc_sc == "l" else (x_ > y_)) else 0
                vs.s.append(("imm32", res_b))
                skip_n = n_sc - 1
            else:
                extra = emit_cmp_result(w_sc, lv, rv, cc_sc, i + n_sc)
                skip_n = n_sc - 1 + extra
            continue

        if name == "PUSH":
            # Sign-extend 8/16-bit fusion: PUSH 255; AND; PUSH 128; XOR; PUSH 128; SUB -> movsx eax, al
            #                              PUSH 65535; AND; PUSH 32768; XOR; PUSH 32768; SUB -> movsx eax, ax
            if ((arg == 255 or arg == 65535) and i + 5 < n_pcs
                    and not any(pcs[i + k] in targets for k in range(1, 6))
                    and names[i + 1] == "AND" and names[i + 2] == "PUSH" and names[i + 3] == "XOR"
                    and names[i + 4] == "PUSH" and names[i + 5] == "SUB"
                    and not any(x in mutate for x in ("PUSH", "AND", "XOR", "SUB"))):
                bit = 128 if arg == 255 else 32768
                if ins[pcs[i + 2]][1] == bit and ins[pcs[i + 4]][1] == bit:
                    v = vs.pop_v()
                    if v[0] in ("imm32", "imm64"):
                        vs.s.append(("imm32", (((v[1] & arg) ^ bit) - bit) & M32))
                    else:
                        r, own = vs.materialize(v)
                        dst = r if own else vs.alloc_reg(avoid=(r,))
                        op2 = 0xBE if arg == 255 else 0xBF
                        a._rex(0, dst, 0, r, force=(op2 == 0xBE and r >= 4))
                        a.b += bytes([0x0F, op2, 0xC0 | ((dst & 7) << 3) | (r & 7)])
                        vs.s.append(("reg", dst))
                    skip_n = 5
                    continue
            vs.s.append(("imm32", arg & M32))
            continue
        if name == "PUSH64":
            vs.s.append(("imm64", arg & M64))
            continue
        if name == "LGET":
            # Pattern 1: LGET a; LGET b; PUSH 1|2|3; SHL; ADD -> lea dst, [ra + rb*scale]
            if (i + 4 < n_pcs and not noimm
                    and pcs[i + 1] not in targets and pcs[i + 2] not in targets
                    and pcs[i + 3] not in targets and pcs[i + 4] not in targets
                    and names[i + 1] == "LGET" and names[i + 2] == "PUSH"
                    and names[i + 3] == "SHL" and names[i + 4] == "ADD"
                    and (ins[pcs[i + 2]][1] & 31) in (1, 2, 3)
                    and not any(x in mutate for x in ("LGET", "PUSH", "SHL", "ADD"))):
                ka = arg
                kb = ins[pcs[i + 1]][1]
                sc_val = 1 << (ins[pcs[i + 2]][1] & 31)
                ra, ra_own = vs.materialize(("loc", ka))
                rb, rb_own = vs.materialize(("loc", kb), avoid=(ra,))
                dst = ra if ra_own else (rb if rb_own else vs.alloc_reg(avoid=(ra, rb)))
                a.lea_sib(0, dst, ra, rb, sc_val, 0)
                vs.s.append(("reg", dst))
                skip_n = 4
                continue
            # Pattern 2: <X on stack>; LGET b; PUSH 1|2|3; SHL; ADD -> lea dst, [rx + rb*scale]
            if (vs.s and i + 3 < n_pcs and not noimm
                    and pcs[i + 1] not in targets and pcs[i + 2] not in targets and pcs[i + 3] not in targets
                    and names[i + 1] == "PUSH" and names[i + 2] == "SHL" and names[i + 3] == "ADD"
                    and (ins[pcs[i + 1]][1] & 31) in (1, 2, 3)
                    and not any(x in mutate for x in ("LGET", "PUSH", "SHL", "ADD"))):
                xv = vs.pop_v()
                sc_val = 1 << (ins[pcs[i + 1]][1] & 31)
                ra, ra_own = vs.materialize(xv)
                rb, rb_own = vs.materialize(("loc", arg), avoid=(ra,))
                dst = ra if ra_own else (rb if rb_own else vs.alloc_reg(avoid=(ra, rb)))
                vs.reg_origin.pop(dst, None)
                a.lea_sib(0, dst, ra, rb, sc_val, 0)
                vs.s.append(("reg", dst))
                skip_n = 3
                continue
            # Pattern 3: LGET b; PUSH 1|2|3; SHL; PUSH const; ADD -> lea dst, [rb*scale + const]
            if (i + 4 < n_pcs and not noimm
                    and pcs[i + 1] not in targets and pcs[i + 2] not in targets
                    and pcs[i + 3] not in targets and pcs[i + 4] not in targets
                    and names[i + 1] == "PUSH" and names[i + 2] == "SHL"
                    and names[i + 3] == "PUSH" and names[i + 4] == "ADD"
                    and (ins[pcs[i + 1]][1] & 31) in (1, 2, 3)
                    and not any(x in mutate for x in ("LGET", "PUSH", "SHL", "ADD"))):
                sc_val = 1 << (ins[pcs[i + 1]][1] & 31)
                c_disp = ins[pcs[i + 3]][1]
                rb, rb_own = vs.materialize(("loc", arg))
                dst = rb if rb_own else vs.alloc_reg(avoid=(rb,))
                vs.reg_origin.pop(dst, None)
                a.lea_scale_disp(0, dst, rb, sc_val, c_disp)
                vs.s.append(("reg", dst))
                skip_n = 4
                continue
            vs.s.append(("loc", arg))
            continue
        if name == "DUP":
            # Pattern 0: 16-bit load fusion (Wasm i32.load16_u / i32.load16_s -> single movzx/movsx word load + 1 BCE!)
            # DUP; LD8 off; SWAP; LD8 off+1; PUSH 8; SHL; OR [; PUSH 65535; AND; PUSH 32768; XOR; PUSH 32768; SUB]
            if (i + 6 < n_pcs and not nomem
                    and not any(pcs[i + k] in targets for k in range(1, 7))
                    and names[i + 1] == "LD8" and names[i + 2] == "SWAP" and names[i + 3] == "LD8"
                    and names[i + 4] == "PUSH" and names[i + 5] == "SHL" and names[i + 6] == "OR"
                    and ins[pcs[i + 3]][1] == ins[pcs[i + 1]][1] + 1 and ins[pcs[i + 4]][1] == 8
                    and not any(x in mutate for x in ("DUP", "LD8", "SWAP", "PUSH", "SHL", "OR"))):
                off16 = ins[pcs[i + 1]][1]
                ld_w = 2
                sk = 6
                if (i + 12 < n_pcs and not any(pcs[i + k] in targets for k in range(7, 13))
                        and names[i + 7] == "PUSH" and ins[pcs[i + 7]][1] == 65535
                        and names[i + 8] == "AND" and names[i + 9] == "PUSH" and ins[pcs[i + 9]][1] == 32768
                        and names[i + 10] == "XOR" and names[i + 11] == "PUSH" and ins[pcs[i + 11]][1] == 32768
                        and names[i + 12] == "SUB"
                        and not any(x in mutate for x in ("AND", "XOR", "SUB"))):
                    ld_w = -2
                    sk = 12
                addr_v = vs.pop_v()
                dst_local, tee_local = None, False
                nxt = i + sk + 1
                if nxt < n_pcs and pcs[nxt] not in targets and "LSET" not in mutate:
                    if names[nxt] == "LSET" and ins[pcs[nxt]][1] in vs.rm:
                        dst_local = ins[pcs[nxt]][1]
                    elif (names[nxt] == "DUP" and nxt + 1 < n_pcs and pcs[nxt + 1] not in targets
                          and names[nxt + 1] == "LSET" and ins[pcs[nxt + 1]][1] in vs.rm):
                        dst_local = ins[pcs[nxt + 1]][1]
                        tee_local = True
                pre_end16 = bb_max_load_end(i + sk + 1, addr_v[1]) if (addr_v[0] == "loc" and "@NOBCE" not in mutate) else -1
                if dst_local is not None:
                    vs.evict_local(dst_local, avoid=(addr_v[1],) if addr_v[0] == "reg" else ())
                    emit_ea_and_access(addr_v, off16, ld_w, False, dst_reg=vs.rm[dst_local], pre_end=pre_end16)
                    vs.invalidate_local_checked(dst_local)
                    if tee_local:
                        vs.s.append(("loc", dst_local))
                        skip_n = sk + 2
                    else:
                        skip_n = sk + 1
                else:
                    dr = emit_ea_and_access(addr_v, off16, ld_w, False, pre_end=pre_end16)
                    vs.s.append(("reg", dr))
                    skip_n = sk
                continue
            # Pattern: DUP; LSET k (Wasm local.tee: 47% of all LSETs!)
            if i + 1 < n_pcs and pcs[i + 1] not in targets and names[i + 1] == "LSET" and "LSET" not in mutate:
                k = ins[pcs[i + 1]][1]
                v = vs.pop_v()
                if k in vs.rm or k in vs.slot:
                    vs.evict_local(k, avoid=(v[1],) if v[0] == "reg" else ())
                    vs.invalidate_local_checked(k)
                    vs.store_val_to_local(k, v)
                    if k in vs.rm:
                        vs.s.append(("loc", k))
                    elif v[0] in ("reg", "imm32", "imm64"):
                        vs.s.append(v)
                    else:
                        vs.s.append(("loc", k))
                else:
                    vs.s.append(v)
                skip_n = 1
                continue
            if vs.s:
                top = vs.s[-1]
                if top[0] in ("imm32", "imm64", "loc", "loc_off", "loc_off_raw"):
                    vs.s.append(top)
                else:
                    r2 = vs.alloc_reg(avoid=(top[1],))
                    a.mov_rr(1, r2, top[1])
                    vs.s.append(("reg", r2))
            else:
                r = vs.alloc_reg()
                a.ld_mem(r, RDI, -8, 8)
                vs.s.append(("reg", r))
            continue
        if name == "LSET":
            v = vs.pop_v()
            if arg in vs.rm or arg in vs.slot:
                vs.evict_local(arg, avoid=(v[1],) if v[0] == "reg" else ())
                vs.invalidate_local_checked(arg)
                vs.store_val_to_local(arg, v)
                if i + 1 < n_pcs and pcs[i + 1] not in targets and names[i + 1] == "LGET" and ins[pcs[i + 1]][1] == arg and "LGET" not in mutate:
                    if arg in vs.rm:
                        vs.s.append(("loc", arg))
                    elif v[0] in ("reg", "imm32", "imm64"):
                        vs.s.append(v)
                    else:
                        vs.s.append(("loc", arg))
                    skip_n = 1
            continue
        if name == "DROP":
            if vs.s:
                vs.s.pop()
            else:
                vs.sub_rdi(8)
            continue
        if name == "SWAP":
            if len(vs.s) >= 2:
                vs.s[-1], vs.s[-2] = vs.s[-2], vs.s[-1]
            elif len(vs.s) == 1:
                vtop = vs.s.pop()
                r = vs.alloc_reg(avoid=(vtop[1],) if vtop[0] == "reg" else ())
                vs.sub_rdi(8)
                a.ld_mem(r, RDI, 0, 8)
                vs.s.append(vtop)
                vs.s.append(("reg", r))
            else:
                r1 = vs.alloc_reg()
                r2 = vs.alloc_reg(avoid=(r1,))
                vs.sub_rdi(16)
                a.ld_mem(r1, RDI, 8, 8)
                a.ld_mem(r2, RDI, 0, 8)
                vs.s.append(("reg", r1))
                vs.s.append(("reg", r2))
            continue
        if name in NOP:
            continue

        # -------- Binary operations --------
        if name in BIN:
            rv = vs.pop_v()
            lv = vs.pop_v(avoid=(rv[1],) if rv[0] == "reg" else ())
            # Constant folding
            if lv[0] in ("imm32", "imm64") and rv[0] in ("imm32", "imm64"):
                if name in ("AND", "OR", "XOR"):
                    is64 = lv[0] == "imm64"
                    m_ = M64 if is64 else M32
                    val = (lv[1] & rv[1]) if name == "AND" else ((lv[1] | rv[1]) if name == "OR" else (lv[1] ^ rv[1]))
                    vs.s.append(("imm64" if is64 else "imm32", val & m_))
                    continue
                folded = _fold_bin(name, lv[1], rv[1])
                if folded is not None:
                    vs.s.append(folded)
                    continue
            # Comparisons: EQ / LTU (with compare+branch fusion!)
            if name in ("EQ", "LTU"):
                cc = "e" if name == "EQ" else "b"
                extra = emit_cmp_result(1, lv, rv, cc, i + 1)
                skip_n = extra
                continue
            # Shifts & rotates
            if name in ("SHL", "SHRU", "SHRS", "ROTR", "SHL64", "SHRU64", "SHRS64", "ROTR64", "ROTL64"):
                is64 = name.endswith("64")
                w = 1 if is64 else 0
                base_op = name[:-2] if is64 else name
                if rv[0] in ("imm32", "imm64") and not noimm:
                    # In-place shift on local reg: LGET k; PUSH c; SHL/SHRU/SHRS; [DUP;] LSET k
                    if lv[0] == "loc" and lv[1] in vs.rm and i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate:
                        lk = lv[1]
                        if names[i + 1] == "LSET" and ins[pcs[i + 1]][1] == lk:
                            vs.evict_local(lk)
                            vs.invalidate_local_checked(lk)
                            a.shift_ri(w, base_op, vs.rm[lk], rv[1])
                            skip_n = 1
                            continue
                        if (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                                and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] == lk):
                            vs.evict_local(lk)
                            vs.invalidate_local_checked(lk)
                            a.shift_ri(w, base_op, vs.rm[lk], rv[1])
                            vs.s.append(("loc", lk))
                            skip_n = 2
                            continue
                    dst = vs.materialize_writable(lv)
                    a.shift_ri(w, base_op, dst, rv[1])
                    vs.s.append(("reg", dst))
                    continue
                # Variable shift: count in RCX!
                if rv[0] == "reg" and rv[1] == RCX:
                    dst = vs.materialize_writable(lv, avoid=(RCX,))
                    a.shift_cl(w, base_op, dst)
                    vs.s.append(("reg", dst))
                else:
                    avoid_l = (lv[1],) if lv[0] == "reg" else ()
                    avoid_r = (rv[1],) if rv[0] == "reg" else ()
                    vs.evict_reg(RCX, avoid=set(avoid_l) | set(avoid_r))
                    if lv[0] == "reg" and lv[1] == RCX:
                        dst = vs.alloc_reg(avoid=(RCX,) + avoid_r)
                        a.mov_rr(1, dst, RCX)
                        vs.move_v_to(rv, RCX)
                    else:
                        vs.move_v_to(rv, RCX)
                        dst = vs.materialize_writable(lv, avoid=(RCX,))
                    a.shift_cl(w, base_op, dst)
                    vs.s.append(("reg", dst))
                continue
            # Early commutative canonicalization so imm->RHS & target local->LHS hit in-place ALU / LEA / BCE!
            if name in ("ADD", "ADD64", "MUL", "MUL64", "AND", "OR", "XOR"):
                if lv[0] in ("imm32", "imm64") and rv[0] not in ("imm32", "imm64"):
                    lv, rv = rv, lv
                elif (rv[0] == "loc" and rv[1] in vs.rm and lv[0] not in ("imm32", "imm64")
                      and i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate):
                    rk = rv[1]
                    if ((names[i + 1] == "LSET" and ins[pcs[i + 1]][1] == rk)
                            or (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                                and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] == rk)):
                        lv, rv = rv, lv
            # In-place local op= imm or non-destructive LEA for ADD/SUB with imm!
            if name in ("ADD", "SUB", "ADD64", "SUB64", "AND", "OR", "XOR") and lv[0] == "loc" and lv[1] in vs.rm and rv[0] in ("imm32", "imm64") and not noimm:
                is64 = name.endswith("64") or (name in ("AND", "OR", "XOR") and rv[0] == "imm64")
                w = 1 if is64 else 0
                base_op_i = name[:-2] if name.endswith("64") else name
                imm_v = s64(rv[1]) if is64 else s32(rv[1])
                if not is64 or fits_i32(imm_v):
                    lk = lv[1]
                    if i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate:
                        if names[i + 1] == "LSET" and ins[pcs[i + 1]][1] == lk:
                            vs.evict_local(lk)
                            vs.invalidate_local_checked(lk)
                            a.alu_ri(w, base_op_i, vs.rm[lk], rv[1])
                            skip_n = 1
                            continue
                        if (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                                and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] == lk):
                            vs.evict_local(lk)
                            vs.invalidate_local_checked(lk)
                            br_f = check_branch_after(i + 3, "ne") if not vs.s else None
                            if br_f is not None:
                                if pc_idx[br_f[1]] <= pc_idx[br_f[3]]:
                                    fuel()
                                a.alu_ri(w, base_op_i, vs.rm[lk], rv[1])
                                a.jcc(br_f[2], ("pc", br_f[1]))
                                skip_n = 2 + br_f[0]
                                continue
                            a.alu_ri(w, base_op_i, vs.rm[lk], rv[1])
                            vs.s.append(("loc", lk))
                            skip_n = 2
                            continue
                    if name in ("ADD", "SUB", "ADD64", "SUB64"):
                        disp = imm_v if name.startswith("ADD") else -imm_v
                        # Direct-to-other-local LEA fusion: LGET a; PUSH c; ADD/SUB; [DUP;] LSET b -> lea r_b, [r_a + disp]
                        if (fits_i32(disp) and i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate):
                            dst_b, tee_b = None, False
                            if names[i + 1] == "LSET" and ins[pcs[i + 1]][1] in vs.rm:
                                dst_b = ins[pcs[i + 1]][1]
                            elif (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                                  and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] in vs.rm):
                                dst_b = ins[pcs[i + 2]][1]
                                tee_b = True
                            if dst_b is not None:
                                vs.evict_local(dst_b)
                                a.lea_disp(w, vs.rm[dst_b], vs.rm[lk], disp)
                                prev_chk = vs.checked.get(("loc", lk), -1) if (name == "ADD" and 0 <= rv[1] <= 0x10000000 and max_mem_possible <= 0x40000000) else -1
                                vs.invalidate_local_checked(dst_b)
                                if prev_chk > rv[1]:
                                    vs.checked[("loc", dst_b)] = prev_chk - rv[1]
                                if tee_b:
                                    vs.s.append(("loc", dst_b))
                                    skip_n = 2
                                else:
                                    skip_n = 1
                                continue
                        # First-class lazy ("loc_off", lk, c) when ("loc", lk) is ALREADY checked in-bounds!
                        # Or lazy ("loc_off_raw", lk, c) for Zero-LEA cold-stub when fed into LD/ST!
                        if name == "ADD" and 0 < rv[1] <= 0x10000000 and max_mem_possible <= 0x40000000:
                            if ("loc", lk) in vs.checked:
                                vs.s.append(("loc_off", lk, rv[1]))
                                continue
                            if i + 1 < n_pcs and pcs[i + 1] not in targets and (
                                    names[i + 1] in LD
                                    or names[i + 1] == "DUP"
                                    or (i + 2 < n_pcs and pcs[i + 2] not in targets
                                        and names[i + 1] in ("LGET", "PUSH", "PUSH64") and names[i + 2] in ST)):
                                vs.s.append(("loc_off_raw", lk, rv[1]))
                                continue
                        if fits_i32(disp):
                            dst = vs.alloc_reg()
                            a.lea_disp(w, dst, vs.rm[lk], disp)
                            if name == "ADD" and 0 <= rv[1] <= 0x10000000:
                                vs.reg_origin[dst] = ("loc_off", lk, rv[1])
                            vs.s.append(("reg", dst))
                            continue
            # In-place local op= reg (LGET k; <reg or reg-local>; ADD/SUB/AND/OR/XOR; [DUP;] LSET k)!
            if (name in ("ADD", "SUB", "ADD64", "SUB64", "AND", "OR", "XOR")
                    and lv[0] == "loc" and lv[1] in vs.rm and rv[0] not in ("imm32", "imm64")
                    and i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate):
                lk = lv[1]
                is_lset = names[i + 1] == "LSET" and ins[pcs[i + 1]][1] == lk
                is_tee = (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                          and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] == lk)
                if is_lset or is_tee:
                    is64_p = name.endswith("64")
                    w_p = 1 if (is64_p or name in ("AND", "OR", "XOR")) else 0
                    bop_p = name[:-2] if is64_p else name
                    vs.evict_local(lk, avoid=(rv[1],) if rv[0] == "reg" else ())
                    br_p = check_branch_after(i + 3, "ne") if (is_tee and not vs.s) else None
                    if br_p is not None and pc_idx[br_p[1]] <= pc_idx[br_p[3]]:
                        fuel()
                    if rv[0] == "loc" and rv[1] not in vs.rm and not nomem:
                        a.alu_rm(w_p, bop_p, vs.rm[lk], RSI, vs.slot[rv[1]])
                    else:
                        rr, _ = vs.materialize(rv)
                        a.alu_rr(w_p, bop_p, vs.rm[lk], rr)
                    vs.invalidate_local_checked(lk)
                    if br_p is not None:
                        a.jcc(br_p[2], ("pc", br_p[1]))
                        skip_n = 2 + br_p[0]
                        continue
                    if is_tee:
                        vs.s.append(("loc", lk))
                        skip_n = 2
                    else:
                        skip_n = 1
                    continue
            # General ALU: ADD, SUB, MUL, AND, OR, XOR, ADD64, SUB64, MUL64
            is64 = name.endswith("64")
            poly = name in ("AND", "OR", "XOR")
            base_op = name[:-2] if is64 else name
            w = 1 if (is64 or poly) else 0
            # Commutative canonicalization: put imm on rhs, or reg on lhs
            comm = base_op in ("ADD", "MUL", "AND", "OR", "XOR")
            if comm and lv[0] in ("imm32", "imm64") and rv[0] not in ("imm32", "imm64"):
                lv, rv = rv, lv
            if comm and rv[0] == "reg" and lv[0] != "reg":
                lv, rv = rv, lv
            # Special case: AND followed by JZ/JNZ (test x, y; jz/jnz)!
            if name == "AND" and check_branch_after(i + 1, "ne") is not None:
                consume, tgt, fcc, br_pc = check_branch_after(i + 1, "ne")
                avoid = tuple(x[1] for x in (lv, rv) if x[0] == "reg")
                if vs.s:
                    _flush_avoiding(avoid)
                if pc_idx[tgt] <= pc_idx[br_pc]:
                    fuel()
                lr, _ = vs.materialize(lv, avoid=(rv[1],) if rv[0] == "reg" else ())
                if rv[0] == "imm32":
                    a.alu_ri(0, "TEST", lr, rv[1])
                elif rv[0] == "imm64" and rv[1] <= 0x7FFFFFFF:
                    a.alu_ri(0, "TEST", lr, rv[1])
                else:
                    rr, _ = vs.materialize(rv, avoid=(lr,))
                    a.alu_rr(1, "TEST", lr, rr)
                a.jcc(fcc, ("pc", tgt))
                skip_n = consume
                continue
            # General ALU (ADD/SUB/OR/XOR) + [EQZ;] JZ/JNZ flag reuse (eliminates redundant test dst, dst!)
            if base_op in ("ADD", "SUB", "OR", "XOR") and check_branch_after(i + 1, "ne") is not None:
                consume, tgt, fcc, br_pc = check_branch_after(i + 1, "ne")
                avoid = tuple(x[1] for x in (lv, rv) if x[0] == "reg")
                if vs.s:
                    _flush_avoiding(avoid)
                if pc_idx[tgt] <= pc_idx[br_pc]:
                    fuel()
                if rv[0] == "imm32" and not noimm:
                    dst = vs.materialize_writable(lv)
                    a.alu_ri(0, base_op, dst, rv[1])
                elif rv[0] == "imm64" and not noimm and fits_i32(s64(rv[1])):
                    dst = vs.materialize_writable(lv)
                    a.alu_ri(1, base_op, dst, rv[1])
                elif rv[0] == "loc" and rv[1] not in vs.rm and not nomem:
                    dst = vs.materialize_writable(lv)
                    a.alu_rm(w, base_op, dst, RSI, vs.slot[rv[1]])
                else:
                    avoid_r = (rv[1],) if rv[0] == "reg" else ()
                    dst = vs.materialize_writable(lv, avoid=avoid_r)
                    rr, _ = vs.materialize(rv, avoid=(dst,))
                    a.alu_rr(w, base_op, dst, rr)
                a.jcc(fcc, ("pc", tgt))
                skip_n = consume
                continue
            # LEA for ADD of two non-writable registers (e.g., two reg locals!) + direct-to-local LEA fusion
            if base_op == "ADD" and lv[0] != "reg" and rv[0] != "reg" and rv[0] not in ("imm32", "imm64"):
                lr, l_own = vs.materialize(lv)
                rr, r_own = vs.materialize(rv, avoid=(lr,))
                if not l_own and not r_own:
                    if i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate:
                        dst_c, tee_c = None, False
                        if names[i + 1] == "LSET" and ins[pcs[i + 1]][1] in vs.rm:
                            dst_c = ins[pcs[i + 1]][1]
                        elif (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                              and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] in vs.rm):
                            dst_c = ins[pcs[i + 2]][1]
                            tee_c = True
                        if dst_c is not None:
                            vs.evict_local(dst_c)
                            a.lea_sib(w, vs.rm[dst_c], lr, rr, 1, 0)
                            vs.invalidate_local_checked(dst_c)
                            if tee_c:
                                vs.s.append(("loc", dst_c))
                                skip_n = 2
                            else:
                                skip_n = 1
                            continue
                    dst = vs.alloc_reg(avoid=(lr, rr))
                    a.lea_sib(w, dst, lr, rr, 1, 0)
                    vs.s.append(("reg", dst))
                    continue
                if l_own:
                    a.alu_rr(w, "ADD", lr, rr)
                    vs.s.append(("reg", lr))
                else:
                    a.alu_rr(w, "ADD", rr, lr)
                    vs.s.append(("reg", rr))
                continue
            # Immediate RHS
            if rv[0] in ("imm32", "imm64") and not noimm:
                if rv[0] == "imm32":
                    w_op = 0
                    dst = vs.materialize_writable(lv)
                    a.alu_ri(w_op, base_op, dst, rv[1])
                    vs.s.append(("reg", dst))
                    continue
                elif fits_i32(s64(rv[1])):
                    dst = vs.materialize_writable(lv)
                    a.alu_ri(1, base_op, dst, rv[1])
                    vs.s.append(("reg", dst))
                    continue
            # Memory-local RHS (avoid extra load!)
            if rv[0] == "loc" and rv[1] not in vs.rm and not nomem:
                dst = vs.materialize_writable(lv)
                a.alu_rm(w, base_op, dst, RSI, vs.slot[rv[1]])
                vs.s.append(("reg", dst))
                continue
            # General reg-reg
            avoid_r = (rv[1],) if rv[0] == "reg" else ()
            dst = vs.materialize_writable(lv, avoid=avoid_r)
            rr, _ = vs.materialize(rv, avoid=(dst,))
            a.alu_rr(w, base_op, dst, rr)
            vs.s.append(("reg", dst))
            continue

        # -------- Unary operations --------
        if name in UN:
            if name == "EQZ":
                v = vs.pop_v()
                if v[0] in ("imm32", "imm64"):
                    vs.s.append(("imm32", 1 if v[1] == 0 else 0))
                    continue
                br = check_branch_after(i + 1, "e")
                if br is not None:
                    consume, tgt, fcc, br_pc = br
                    avoid = (v[1],) if v[0] == "reg" else ()
                    if vs.s:
                        _flush_avoiding(avoid)
                    if pc_idx[tgt] <= pc_idx[br_pc]:
                        fuel()
                    r, _ = vs.materialize(v)
                    a.alu_rr(1, "TEST", r, r)
                    a.jcc(fcc, ("pc", tgt))
                    skip_n = consume
                    continue
                r, own = vs.materialize(v)
                dst = r if own else vs.alloc_reg(avoid=(r,))
                a.alu_rr(1, "TEST", r, r)
                a.setcc("e", dst)
                vs.s.append(("reg", dst))
                continue
            if name in ("WRAP", "EXTU"):
                v = vs.pop_v()
                if v[0] in ("imm32", "imm64"):
                    vs.s.append(("imm32" if name == "WRAP" else "imm64", v[1] & M32))
                    continue
                r, own = vs.materialize(v)
                dst = r if own else vs.alloc_reg()
                a.mov_rr(0, dst, r)
                vs.s.append(("reg", dst))
                continue
            if name == "EXTS":
                v = vs.pop_v()
                if v[0] in ("imm32", "imm64"):
                    vs.s.append(("imm64", s32(v[1]) & M64))
                    continue
                r, own = vs.materialize(v)
                dst = r if own else vs.alloc_reg()
                a._rex(1, dst, 0, r)
                a.b += bytes([0x63, 0xC0 | ((dst & 7) << 3) | (r & 7)])
                vs.s.append(("reg", dst))
                continue
            if name in ("EXT8S64", "EXT16S64"):
                v = vs.pop_v()
                r, own = vs.materialize(v)
                dst = r if own else vs.alloc_reg()
                op2 = 0xBE if name == "EXT8S64" else 0xBF
                a._rex(1, dst, 0, r, force=(op2 == 0xBE and r >= 4))
                a.b += bytes([0x0F, op2, 0xC0 | ((dst & 7) << 3) | (r & 7)])
                vs.s.append(("reg", dst))
                continue
            # POPCNT / POPCNT64
            vs.pop_to(RAX)
            vs.evict_reg(RCX, avoid=(RAX,))
            vs.evict_reg(RDX, avoid=(RAX, RCX))
            a.raw(UN[name])
            vs.s.append(("reg", RAX))
            continue

        # -------- Loads & Stores --------
        if name in LD:
            size = LD[name][0]
            addr_v = vs.pop_v()
            # In-place 32-bit RMW: [addr; addr; LD32 off; PUSH c; ADD/SUB; ST32 off] -> add/sub dword [mem], c!
            if (name == "LD32" and not noimm and not nomem
                    and addr_v[0] in ("loc", "imm32")
                    and vs.s and vs.s[-1] == addr_v
                    and i + 3 < n_pcs and not any(pcs[i + k] in targets for k in range(1, 4))
                    and names[i + 1] == "PUSH" and names[i + 2] in ("ADD", "SUB")
                    and names[i + 3] == "ST32" and ins[pcs[i + 3]][1] == arg
                    and not any(x in mutate for x in ("PUSH", "ADD", "SUB", "ST32"))):
                ea_rmw = emit_ea_checked_only(addr_v, arg, 4)
                if ea_rmw is not None:
                    vs.s.pop()
                    c_rmw = ins[pcs[i + 1]][1]
                    op_rmw = names[i + 2]
                    if ea_rmw[0] == "abs":
                        a.alu_mi32(op_rmw, RBX, ea_rmw[2], c_rmw)
                    else:
                        a.alu_sibi32(op_rmw, RBX, ea_rmw[1], ea_rmw[2], c_rmw)
                    skip_n = 3
                    continue
            # Memory-operand CMP/TEST + branch fusion
            if not noimm and not nomem and i + 2 < n_pcs and pcs[i + 1] not in targets:
                n1 = names[i + 1]
                # (a) LD; [EQZ;] JZ/JNZ -> cmp [mem], 0; jcc
                if n1 in ("EQZ", "JZ", "JNZ"):
                    br = check_branch_after(i + 1, "ne")
                    if br is not None:
                        consume, tgt, fcc, br_pc = br
                        avoid_a = (addr_v[1],) if addr_v[0] == "reg" else ()
                        if vs.s:
                            _flush_avoiding(avoid_a)
                        ea = emit_ea_checked_only(addr_v, arg, size)
                        if ea is not None:
                            if pc_idx[tgt] <= pc_idx[br_pc]:
                                fuel()
                            if ea[0] == "abs":
                                a.cmp_mi(RBX, ea[2], 0, size)
                            else:
                                a.cmp_sibi(RBX, ea[1], ea[2], 0, size)
                            a.jcc(fcc, ("pc", tgt))
                            skip_n = consume
                            continue
                # (b) LD; PUSH imm; (EQ | LTU | AND); [EQZ;] JZ/JNZ -> cmp/test [mem], imm; jcc
                if (n1 in ("PUSH", "PUSH64") and n1 not in mutate and i + 3 < n_pcs
                        and pcs[i + 2] not in targets and names[i + 2] in ("EQ", "LTU", "AND")
                        and names[i + 2] not in mutate):
                    imm_c = ins[pcs[i + 1]][1] & (M64 if n1 == "PUSH64" else M32)
                    op2 = names[i + 2]
                    ok_imm = False
                    if op2 == "AND":
                        if size == 1:
                            ok_imm = True
                        elif size == 4:
                            ok_imm = (n1 == "PUSH")
                        else:
                            ok_imm = (imm_c <= 0x7FFFFFFF)
                    else:
                        if size == 1:
                            ok_imm = (imm_c <= 255)
                        elif size == 4:
                            ok_imm = (n1 == "PUSH")
                        else:
                            ok_imm = fits_i32(s64(imm_c))
                    if ok_imm:
                        cc0 = "ne" if op2 == "AND" else ("e" if op2 == "EQ" else "b")
                        br = check_branch_after(i + 3, cc0)
                        if br is not None:
                            consume, tgt, fcc, br_pc = br
                            avoid_a = (addr_v[1],) if addr_v[0] == "reg" else ()
                            if vs.s:
                                _flush_avoiding(avoid_a)
                            ea = emit_ea_checked_only(addr_v, arg, size)
                            if ea is not None:
                                if pc_idx[tgt] <= pc_idx[br_pc]:
                                    fuel()
                                if op2 == "AND":
                                    if ea[0] == "abs":
                                        a.test_mi(RBX, ea[2], imm_c, size)
                                    else:
                                        a.test_sibi(RBX, ea[1], ea[2], imm_c, size)
                                else:
                                    if ea[0] == "abs":
                                        a.cmp_mi(RBX, ea[2], imm_c, size)
                                    else:
                                        a.cmp_sibi(RBX, ea[1], ea[2], imm_c, size)
                                a.jcc(fcc, ("pc", tgt))
                                skip_n = 2 + consume
                                continue
                # (c) LD32/LD64; LGET m (in reg); EQ/LTU; [EQZ;] JZ/JNZ -> cmp r_m, [mem]; jcc!
                if (size in (4, 8) and n1 == "LGET" and "LGET" not in mutate
                        and ins[pcs[i + 1]][1] in vs.rm and i + 3 < n_pcs
                        and pcs[i + 2] not in targets and names[i + 2] in ("EQ", "LTU")
                        and names[i + 2] not in mutate):
                    op2 = names[i + 2]
                    cc0 = "e" if op2 == "EQ" else "b"
                    br = check_branch_after(i + 3, cc0)
                    if br is not None:
                        consume, tgt, fcc, br_pc = br
                        avoid_a = (addr_v[1],) if addr_v[0] == "reg" else ()
                        if vs.s:
                            _flush_avoiding(avoid_a)
                        ea = emit_ea_checked_only(addr_v, arg, size)
                        if ea is not None:
                            if pc_idx[tgt] <= pc_idx[br_pc]:
                                fuel()
                            rm_r = vs.rm[ins[pcs[i + 1]][1]]
                            w_c = 1 if size == 8 else 0
                            if ea[0] == "abs":
                                a.alu_rm(w_c, "CMP", rm_r, RBX, ea[2])
                            else:
                                a.cmp_rsib(w_c, rm_r, RBX, ea[1], ea[2])
                            a.jcc(CC_SWAP[fcc], ("pc", tgt))
                            skip_n = 2 + consume
                            continue
            # Direct-to-local fusion: LD followed by LSET k or DUP; LSET k (when k in rm)!
            dst_local = None
            tee_local = False
            if i + 1 < n_pcs and pcs[i + 1] not in targets and "LSET" not in mutate:
                if names[i + 1] == "LSET" and ins[pcs[i + 1]][1] in vs.rm:
                    dst_local = ins[pcs[i + 1]][1]
                elif (names[i + 1] == "DUP" and "DUP" not in mutate and i + 2 < n_pcs
                      and pcs[i + 2] not in targets and names[i + 2] == "LSET" and ins[pcs[i + 2]][1] in vs.rm):
                    dst_local = ins[pcs[i + 2]][1]
                    tee_local = True
            pre_end = bb_max_load_end(i + 1, addr_v[1]) if (addr_v[0] == "loc" and "@NOBCE" not in mutate) else -1
            if dst_local is not None:
                vs.evict_local(dst_local, avoid=(addr_v[1],) if addr_v[0] == "reg" else ())
                emit_ea_and_access(addr_v, arg, size, False, dst_reg=vs.rm[dst_local], pre_end=pre_end)
                vs.invalidate_local_checked(dst_local)
                if tee_local:
                    vs.s.append(("loc", dst_local))
                    skip_n = 2
                else:
                    skip_n = 1
                continue
            dr = emit_ea_and_access(addr_v, arg, size, False, pre_end=pre_end)
            vs.s.append(("reg", dr))
            continue

        if name in ST:
            size = ST[name][0]
            val_v = vs.pop_v()
            addr_v = vs.pop_v(avoid=(val_v[1],) if val_v[0] == "reg" else ())
            emit_ea_and_access(addr_v, arg, size, True, val_v=val_v)
            continue

        # -------- Control flow --------
        if name == "JMP":
            vs.flush()
            if pc_idx[arg] <= i:
                fuel()
            a.jmp(("pc", arg))
            vs.checked.clear()
            continue

        if name in ("JZ", "JNZ"):
            # Branchless SELECT fusion: JZ +3; DROP; JMP +5; SWAP; DROP -> test + cmove!
            if name == "JZ" and is_select(i):
                cond_v = vs.pop_v()
                c_avoid = (cond_v[1],) if cond_v[0] == "reg" else ()
                vf = vs.pop_v(avoid=c_avoid)
                f_avoid = c_avoid + ((vf[1],) if vf[0] == "reg" else ())
                vt = vs.pop_v(avoid=f_avoid)
                if cond_v[0] in ("imm32", "imm64"):
                    vs.s.append(vt if cond_v[1] != 0 else vf)
                else:
                    dst = vs.materialize_writable(vt, avoid=f_avoid)
                    alt, _ = vs.materialize(vf, avoid=(dst,) + c_avoid)
                    cr, _ = vs.materialize(cond_v, avoid=(dst, alt))
                    a.alu_rr(1, "TEST", cr, cr)
                    a.cmov("e", dst, alt)
                    vs.s.append(("reg", dst))
                if tcount.get(pcs[i + 5], 0) == 1:
                    no_flush_targets.add(pcs[i + 5])
                skip_n = 4
                continue
            v = vs.pop_v()
            avoid = (v[1],) if v[0] == "reg" else ()
            if vs.s:
                _flush_avoiding(avoid)
            if pc_idx[arg] <= i:
                fuel()
            if v[0] in ("imm32", "imm64"):
                taken = (v[1] == 0) if name == "JZ" else (v[1] != 0)
                if taken:
                    a.jmp(("pc", arg))
            else:
                r, _ = vs.materialize(v)
                a.alu_rr(1, "TEST", r, r)
                a.jcc("e" if name == "JZ" else "ne", ("pc", arg))
            continue

        if name == "JTAB":
            v = vs.pop_v()
            avoid = (v[1],) if v[0] == "reg" else ()
            if vs.s:
                _flush_avoiding(avoid)
            if any(pc_idx[t] <= i for t in arg):
                fuel()
            vs.move_v_to(v, RAX)
            a.alu_ri(0, "CMP", RAX, len(arg) - 1)
            a.jcc("ae", ("pc", arg[-1]))
            # Outlined jump table in cold tail of .text -> keeps L1 I-cache & uop-cache clean!
            jt_lbl = a.new()
            a.raw("48 8D 15")
            a._rel32(jt_lbl)
            a.raw("48 63 04 82 48 01 D0 FF E0")
            jtab_out.append((jt_lbl, arg[:-1]))
            vs.checked.clear()
            continue

        if name == "PRET":
            nout = pnout[cur_proc_pc]
            if cur_meta["fast"] and nout == 1:
                v = vs.pop_v()
                vs.move_v_to(v, RAX)
                vs.s = []
            else:
                vs.flush()
            if "@BALANCE" in mutate:
                if bal_d == 0:
                    a.raw("59 48 39 F9")
                else:
                    a.raw("59 48 81 C1 " + " ".join("%02X" % b_ for b_ in struct.pack("<i", bal_d)) + " 48 39 F9")
                a.jcc("ne", "t118")
            if cur_meta["fsize"]:
                a.alu_ri(1, "SUB", RSI, cur_meta["fsize"])
            if cur_meta["has_call"]:
                a.raw("FF 45 10")
            for r_ in reversed(cur_meta["saved_regs"]):
                a.pop_r(r_)
            a.b.append(0xC3)
            vs.checked.clear()
            continue

        if name == "PCALL":
            tm = meta.get(arg)
            if tm is not None and tm["fast"]:
                tgt_pc = arg
                nin_c = pinfo[arg][0]
                nout_c = pnout[arg]
                # Generalized leaf tail-call TCO across any fast proc (exact depth & fuel semantics!)
                tail_skip = 0
                if (tgt_pc != cur_proc_pc and cur_meta["fast"] and not tm["has_call"]
                        and pnout[cur_proc_pc] == nout_c):
                    if i + 1 < n_pcs and pcs[i + 1] not in targets and names[i + 1] == "PRET":
                        tail_skip = 1
                    elif (i + 3 < n_pcs and pcs[i + 1] not in targets and names[i + 1] == "LSET"
                          and names[i + 2] == "LGET" and ins[pcs[i + 2]][1] == ins[pcs[i + 1]][1]
                          and pcs[i + 3] not in targets and names[i + 3] == "PRET"):
                        tail_skip = 3 if pcs[i + 2] not in targets else 1
                if tail_skip:
                    if len(vs.s) > nin_c:
                        vs.flush(keep=nin_c)
                    load_fast_args(nin_c)
                    if "@BALANCE" in mutate:
                        a.raw("48 39 3C 24")
                        a.jcc("ne", "t118")
                        a.raw("48 83 C4 08")
                    if cur_meta["fsize"]:
                        a.alu_ri(1, "SUB", RSI, cur_meta["fsize"])
                    if cur_meta["has_call"]:
                        a.raw("83 7D 10 00")
                        a.jcc("le", "t110")
                        a.raw("FF 45 10")
                    for r_ in reversed(cur_meta["saved_regs"]):
                        a.pop_r(r_)
                    a.jmp(("fast", tgt_pc))
                    vs.checked.clear()
                    skip_n = tail_skip
                    continue
                if len(vs.s) > nin_c:
                    vs.flush(keep=nin_c)
                load_fast_args(nin_c)
                a.call(("fast", tgt_pc))
                if nout_c == 1:
                    vs.s.append(("reg", RAX))
            else:
                vs.rdi_added = True
                vs.flush()
                a.call(("pc", arg))
            continue

        if name == "CALLI":
            nin_c, nout_c = len(types[arg][0]), len(types[arg][1])
            if fast_all and nin_c <= 4 and nout_c <= 1:
                idx_v = vs.pop_v()
                avoid_i = (idx_v[1],) if idx_v[0] == "reg" else ()
                if len(vs.s) > nin_c:
                    vs.flush(keep=nin_c, avoid=avoid_i)
                # Ensure at least 2 scratch regs are free for table lookup without spilling all args unnecessarily
                while len(vs.used_regs()) >= len(vs.scratch) - 1 and vs.s:
                    first_r = next((idx_r for idx_r, vv in enumerate(vs.s) if vv[0] == "reg"), None)
                    if first_r is None:
                        break
                    vs.spill_prefix(first_r + 1, avoid_i)
                r_idx = vs.materialize_writable(idx_v)
                used_now = vs.used_regs() | {r_idx}
                loc_regs = set(vs.rm.values())
                # Prefer allocating r_tab directly in a free non-arg register (R11 first, then RDX/RCX)
                non_arg_free = [r_ for r_ in reversed(ARG_REGS[nin_c:]) if r_ in vs.scratch and r_ not in used_now and r_ not in loc_regs]
                r_tab = non_arg_free[0] if non_arg_free else vs.alloc_reg(avoid=(r_idx,))
                a.alu_ri(0, "CMP", r_idx, len(u.table))
                a.jcc("ae", "t113")
                a._rex(1, 0, 0, r_tab)
                a.b.append(0xB8 + (r_tab & 7))
                a.reloc(0)
                a.shift_ri(1, "SHL", r_idx, 4)
                a.alu_rr(1, "ADD", r_idx, r_tab)
                a.ld_mem(r_tab, r_idx, 0, 8)
                a.alu_rr(1, "TEST", r_tab, r_tab)
                a.jcc("e", "t113")
                # cmp dword [r_idx + 8], canon[arg]
                a.cmp_mi(r_idx, 8, canon[arg], 4)
                a.jcc("ne", "t114")
                wlen = WRAP_LEN[(nin_c, nout_c)]
                if wlen:
                    a.alu_ri(1, "ADD", r_tab, wlen)
                # Direct call via any non-clobbered scratch reg in ARG_REGS[nin_c:], avoiding [rbp+0x60] store-forwarding stall!
                if nin_c == 0:
                    a._rex(0, 0, 0, r_tab)
                    a.b += bytes([0xFF, 0xD0 | (r_tab & 7)])
                else:
                    live_arg_regs = vs.used_regs() | loc_regs
                    if r_tab in ARG_REGS[nin_c:] and r_tab not in live_arg_regs:
                        call_r = r_tab
                    else:
                        cands = [r_ for r_ in reversed(ARG_REGS[nin_c:]) if r_ in vs.scratch and r_ not in live_arg_regs]
                        call_r = cands[0] if cands else None
                    if call_r is not None:
                        if call_r != r_tab:
                            a.mov_rr(1, call_r, r_tab)
                        load_fast_args(nin_c)
                        a._rex(0, 0, 0, call_r)
                        a.b += bytes([0xFF, 0xD0 | (call_r & 7)])
                    else:
                        a.st_mem_r(RBP, 0x60, r_tab, 8)
                        load_fast_args(nin_c)
                        a.raw("FF 55 60")  # call qword [rbp+0x60]
                if nout_c == 1:
                    vs.s.append(("reg", RAX))
                continue
            vs.rdi_added = True
            idx_v = vs.pop_v()
            avoid = (idx_v[1],) if idx_v[0] == "reg" else ()
            if vs.s:
                _flush_avoiding(avoid)
            vs.move_v_to(idx_v, RAX)
            a.alu_ri(0, "CMP", RAX, len(u.table))
            a.jcc("ae", "t113")
            a.raw("48 BA")
            a.reloc(0)
            a.raw("48 C1 E0 04 48 8B 0C 02 48 85 C9")
            a.jcc("e", "t113")
            a.raw("81 7C 02 08")
            a.i32(canon[arg])
            a.jcc("ne", "t114")
            a.raw("FF D1")
            continue

        if name == "HOST":
            vs.flush()
            nin_h, nout_h = len(types[u.ports[arg][1]][0]), len(types[u.ports[arg][1]][1])
            for r_ in HOST_VOL:
                a.push_r(r_)
            if nin_h:
                vs.sub_rdi(8 * nin_h)
            if abi == "image":
                a.call(("port", arg))
                if nout_h:
                    vs.add_rdi(8 * nout_h)
                for r_ in reversed(HOST_VOL):
                    a.pop_r(r_)
                continue
            if abi == "win64":
                a.raw("B9")
                a.i32(arg)
                a.raw("48 89 FA")
            else:
                a.raw("48 89 7D 60 48 89 75 68 48 89 FE BF")
                a.i32(arg)
            a.raw("49 89 E2 48 83 E4 F0 48 83 EC 30 4C 89 54 24 20 48 B8")
            a.reloc(1)
            a.raw("FF D0 48 8B 64 24 20")
            if abi != "win64":
                a.raw("48 8B 7D 60 48 8B 75 68")
            a.raw("48 83 7D 28 00")
            a.jcc("ne", "tdyn")
            if nout_h:
                vs.add_rdi(8 * nout_h)
            for r_ in reversed(HOST_VOL):
                a.pop_r(r_)
            continue

        # -------- Remaining integer ops (DIV/REM, CLZ/CTZ, MSIZE/MGROW, FILL/MOVE, TRAP/RESP, FLOAT) --------
        if name in ("DIVU", "REMU"):
            if vs.s and vs.s[-1][0] in ("imm32", "imm64") and vs.s[-1][1] != 0 and (vs.s[-1][1] & (vs.s[-1][1] - 1)) == 0:
                d_pow = vs.s.pop()[1]
                lv_d = vs.pop_v()
                dst = vs.materialize_writable(lv_d)
                if name == "DIVU":
                    sh = d_pow.bit_length() - 1
                    if sh:
                        a.shift_ri(1, "SHRU", dst, sh)
                else:
                    mask = d_pow - 1
                    if mask == 0:
                        a.mov_ri(dst, 0, False)
                    elif mask <= 0x7FFFFFFF:
                        a.alu_ri(0, "AND", dst, mask)
                    else:
                        mr = vs.alloc_reg(avoid=(dst,))
                        a.mov_ri(mr, mask, True)
                        a.alu_rr(1, "AND", dst, mr)
                vs.s.append(("reg", dst))
                continue
            vs.pop2_to_ac()
            vs.evict_reg(RDX, avoid=(RAX, RCX))
            a.raw("48 85 C9")
            a.jcc("e", "t106")
            a.raw("31 D2 48 F7 F1" + (" 48 89 D0" if name == "REMU" else ""))
            vs.s.append(("reg", RAX))
            continue

        if name in ("DIVS", "REMS", "DIVS64", "REMS64"):
            w_s = "48 " if name.endswith("64") else ""
            const_safe = False
            if vs.s and vs.s[-1][0] in ("imm32", "imm64"):
                d_raw = vs.s[-1][1] & (M64 if w_s else M32)
                d_s = s64(d_raw) if w_s else s32(d_raw)
                const_safe = d_s not in (0, -1)
            vs.pop2_to_ac()
            vs.evict_reg(RDX, avoid=(RAX, RCX))
            if const_safe:
                a.raw((w_s + "99 " + w_s + "F7 F9") + ((" " + w_s + "89 D0") if name.startswith("REM") else ""))
                vs.s.append(("reg", RAX))
                continue
            go, done = a.new(), a.new()
            a.raw(w_s + "85 C9")
            a.jcc("e", "t106")
            a.raw(w_s + "83 F9 FF")
            a.jcc("ne", go)
            if name.startswith("DIV"):
                a.raw("48 BA 00 00 00 00 00 00 00 80 48 39 D0" if w_s else "3D 00 00 00 80")
                a.jcc("e", "t112")
            else:
                a.raw("31 C0")
                a.jmp(done)
            a.label(go)
            a.raw((w_s + "99 " + w_s + "F7 F9") + ((" " + w_s + "89 D0") if name.startswith("REM") else ""))
            a.label(done)
            vs.s.append(("reg", RAX))
            continue

        if name in ("CLZ", "CTZ", "CLZ64", "CTZ64"):
            w_s = "48 " if name.endswith("64") else ""
            vs.pop_to(RAX)
            go, done = a.new(), a.new()
            a.raw(w_s + "85 C0")
            a.jcc("ne", go)
            a.raw("B8 40 00 00 00" if w_s else "B8 20 00 00 00")
            a.jmp(done)
            a.label(go)
            if name.startswith("CLZ"):
                a.raw(w_s + "0F BD C0 " + w_s + ("83 F0 3F" if w_s else "83 F0 1F"))
            else:
                a.raw(w_s + "0F BC C0")
            a.label(done)
            vs.s.append(("reg", RAX))
            continue

        if name == "MSIZE":
            dr = vs.alloc_reg()
            a.ld_mem(dr, RBP, 0x18, 4)
            vs.s.append(("reg", dr))
            continue

        if name == "MGROW":
            vs.pop_to(RAX)
            vs.evict_reg(RCX, avoid=(RAX,))
            vs.evict_reg(RDX, avoid=(RAX, RCX))
            fail, done = a.new(), a.new()
            a.raw("8B 4D 18 48 8D 14 01 48 3B 55 20")
            a.jcc("a", fail)
            a.raw("89 55 18 48 C1 E0 10 48 01 45 00 89 C8")
            a.jmp(done)
            a.label(fail)
            a.raw("B8 FF FF FF FF")
            a.label(done)
            vs.s.append(("reg", RAX))
            continue

        if name == "FILL":
            # Hybrid fast FILL: SSE2 16B + 8/4/2/1-byte tail for < 64B (zero ERMS startup cost!), ERMS rep stosb for >= 64B
            vs.flush()
            big, loop16, t8, t4, t2, t1, done = a.new(), a.new(), a.new(), a.new(), a.new(), a.new(), a.new()
            a.raw(POP_C + POP_D + POP_A + "48 05")
            a.i32(G)
            a.raw("4C 8D 1C 08 4C 3B 5D 00")
            a.jcc("a", "t102")
            a.raw("48 85 C9")
            a.jcc("e", done)
            a.raw("48 01 D8 48 83 F9 40")
            a.jcc("ae", big)
            a.raw("0F B6 D2 49 BB 01 01 01 01 01 01 01 01 49 0F AF D3 48 83 F9 10")
            a.jcc("b", t8)
            a.raw("66 48 0F 6E C2 66 0F 6C C0")  # movq xmm0, rdx; punpcklqdq xmm0, xmm0
            a.label(loop16)
            a.raw("F3 0F 7F 00 48 83 C0 10 48 83 E9 10 48 83 F9 10")
            a.jcc("ae", loop16)
            a.label(t8)
            a.raw("F6 C1 08")
            a.jcc("e", t4)
            a.raw("48 89 10 48 83 C0 08")
            a.label(t4)
            a.raw("F6 C1 04")
            a.jcc("e", t2)
            a.raw("89 10 48 83 C0 04")
            a.label(t2)
            a.raw("F6 C1 02")
            a.jcc("e", t1)
            a.raw("66 89 10 48 83 C0 02")
            a.label(t1)
            a.raw("F6 C1 01")
            a.jcc("e", done)
            a.raw("88 10")
            a.jmp(done)
            a.label(big)
            a.raw("49 89 FB 48 89 C7 89 D0 F3 AA 4C 89 DF")
            a.label(done)
            continue

        if name == "MOVE":
            # Hybrid fast MOVE: true overlap check (0 < dst - src < len), SSE2 16B + 8/4/2/1B < 64B, ERMS >= 64B, 8B backward!
            vs.flush()
            fwd, big_fwd, fl16, ft8, ft4, ft2, ft1, back, back8, back1, done = (
                a.new(), a.new(), a.new(), a.new(), a.new(), a.new(), a.new(), a.new(), a.new(), a.new(), a.new())
            a.raw(POP_C + POP_D + POP_A + "48 05")
            a.i32(G)
            a.raw("48 81 C2")
            a.i32(G)
            a.raw("4C 8D 1C 08 4C 3B 5D 00")
            a.jcc("a", "t102")
            a.raw("4C 8D 1C 0A 4C 3B 5D 00")
            a.jcc("a", "t102")
            a.raw("48 85 C9")
            a.jcc("e", done)
            a.raw("48 01 D8 48 01 DA 48 39 D0")
            a.jcc("be", fwd)
            a.raw("49 89 C3 49 29 D3 49 39 CB")
            a.jcc("b", back)
            a.label(fwd)
            a.raw("48 83 F9 40")
            a.jcc("ae", big_fwd)
            a.raw("48 83 F9 10")
            a.jcc("b", ft8)
            a.label(fl16)
            a.raw("F3 0F 6F 02 F3 0F 7F 00 48 83 C0 10 48 83 C2 10 48 83 E9 10 48 83 F9 10")
            a.jcc("ae", fl16)
            a.label(ft8)
            a.raw("F6 C1 08")
            a.jcc("e", ft4)
            a.raw("4C 8B 1A 4C 89 18 48 83 C0 08 48 83 C2 08")
            a.label(ft4)
            a.raw("F6 C1 04")
            a.jcc("e", ft2)
            a.raw("44 8B 1A 44 89 18 48 83 C0 04 48 83 C2 04")
            a.label(ft2)
            a.raw("F6 C1 02")
            a.jcc("e", ft1)
            a.raw("66 44 8B 1A 66 44 89 18 48 83 C0 02 48 83 C2 02")
            a.label(ft1)
            a.raw("F6 C1 01")
            a.jcc("e", done)
            a.raw("44 8A 1A 44 88 18")
            a.jmp(done)
            a.label(big_fwd)
            a.raw("57 56 48 89 C7 48 89 D6 F3 A4 5E 5F")
            a.jmp(done)
            a.label(back)
            # r11 holds dst - src (> 0 and < rcx); if dst - src >= 8 and rcx >= 8, copy 8B chunks backward!
            a.raw("49 83 FB 08")
            a.jcc("b", back1)
            a.raw("48 83 F9 08")
            a.jcc("b", back1)
            a.label(back8)
            a.raw("4C 8B 5C 0A F8 4C 89 5C 08 F8 48 83 E9 08 48 83 F9 08")
            a.jcc("ae", back8)
            a.raw("48 85 C9")
            a.jcc("e", done)
            a.label(back1)
            a.raw("44 8A 5C 0A FF 44 88 5C 08 FF 48 FF C9")
            a.jcc("ne", back1)
            a.label(done)
            continue

        if name == "TRAP":
            vs.flush()
            a.jmp("t115")
            vs.checked.clear()
            continue

        if name == "RESP":
            vs.flush()
            a.jmp("t105")
            vs.checked.clear()
            continue

        if name in B.FLOAT_OPS:
            # Register-direct VStack lowering for common SSE2 float ops (zero flush / zero [rdi] traffic!)
            fp = name.split("_")
            ft, fo = fp[1], "_".join(fp[2:])
            if ft in ("F32", "F64"):
                d_ = ft == "F64"
                pre_ = "F2 " if d_ else "F3 "
                if fo in FARITH:
                    vs.pop2_to_ac()
                    a.raw(((X0A + X1C) if d_ else (S0A + S1C)) + pre_ + "0F " + FARITH[fo] + " C1 " + (AX0 if d_ else AS0))
                    vs.s.append(("reg", RAX))
                    continue
                if fo in FCMP:
                    rm_, setcc_ = FCMP[fo]
                    vs.pop2_to_ac()
                    a.raw(((X0A + X1C) if d_ else (S0A + S1C)) + ("66 " if d_ else "") + "0F 2E " + rm_ + " " + setcc_ + " " + SETB)
                    vs.s.append(("reg", RAX))
                    continue
                if fo == "SQRT":
                    vs.pop_to(RAX)
                    a.raw((X0A if d_ else S0A) + pre_ + "0F 51 C0 " + (AX0 if d_ else AS0))
                    vs.s.append(("reg", RAX))
                    continue
                if fo == "ABS":
                    vs.pop_to(RAX)
                    a.raw("48 0F BA F0 3F" if d_ else "25 FF FF FF 7F")
                    vs.s.append(("reg", RAX))
                    continue
                if fo == "NEG":
                    vs.pop_to(RAX)
                    a.raw("48 0F BA F8 3F" if d_ else "35 00 00 00 80")
                    vs.s.append(("reg", RAX))
                    continue
                if fo == "CONVERT_I32_S":
                    vs.pop_to(RAX)
                    a.raw(pre_ + "0F 2A C0 " + (AX0 if d_ else AS0))
                    vs.s.append(("reg", RAX))
                    continue
                if fo in ("CONVERT_I32_U", "CONVERT_I64_S"):
                    vs.pop_to(RAX)
                    a.raw(pre_ + "48 0F 2A C0 " + (AX0 if d_ else AS0))
                    vs.s.append(("reg", RAX))
                    continue
                if fo == "DEMOTE_F64":
                    vs.pop_to(RAX)
                    a.raw(X0A + "F2 0F 5A C0 " + AS0)
                    vs.s.append(("reg", RAX))
                    continue
                if fo == "PROMOTE_F32":
                    vs.pop_to(RAX)
                    a.raw(S0A + "F3 0F 5A C0 " + AX0)
                    vs.s.append(("reg", RAX))
                    continue
            vs.rdi_added = True
            vs.flush()
            emit_float(a, name)
            continue

        raise KeyError("no template for " + name)

    vs.flush()
    if stack_chk_span is not None and not vs.rdi_added:
        a.dead.append(stack_chk_span)
    # Emit out-of-line cold stubs for rare 32-bit address wraparound cases (zero hot I-cache footprint!)
    for _kind_s, cold_lbl, back_lbl, base_r, tmp, off_c, arg_c, size_c, is_st, dr, st_info in cold_stubs:
        bsz = abs(size_c)
        a.label(cold_lbl)
        a.lea_disp(0, tmp, base_r, off_c)
        a.alu_ri(1, "ADD", tmp, arg_c + bsz)
        a.alu_rm(1, "CMP", tmp, RBP, 0)
        a.jcc("a", "t102")
        a.alu_ri(1, "SUB", tmp, bsz)
        if not is_st:
            a.ld_sib(dr, RBX, tmp, 0, size_c)
        elif st_info[0] == "imm":
            a.st_sib_i(RBX, tmp, 0, st_info[1], size_c)
        else:
            a.st_sib_r(RBX, tmp, 0, st_info[1], size_c)
        a.jmp(back_lbl)
    # Emit trap stubs at end of .text so EVERY trap conditional jump (t101/t102/t110/t111/t113/t114)
    # is a FORWARD branch (statically predicted NOT-TAKEN on BTB miss!).
    if abi == "image":
        a.label("t120")
        a.raw("B8 78 00 00 00 48 8B 65 08")
        a.jmp("exit")
    for c in TRAPS:
        a.label("t%d" % c)
        a.raw("B8")
        a.i32(c)
        a.raw("48 8B 65 08")
        a.jmp("exit")
    a.label("tdyn")
    a.raw("8B 45 28 48 8B 65 08")
    a.jmp("exit")
    # Emit outlined jump tables at end of .text (4-byte aligned, separated from hot I-cache lines!)
    for jt_lbl, jt_targets in jtab_out:
        while len(a.b) & 3:
            a.b.append(0x90)
        a.label(jt_lbl)
        base_jt = len(a.b)
        for t_jt in jt_targets:
            a.tab32(base_jt, ("pc", t_jt))
    if emit_ports is not None:
        emit_ports(a, u)
    code = a.finish()
    return code, {pc: a.lab[("pc", pc)] for pc in pinfo}, list(a.rel), dict(instr=orig_n_ins, bytes=len(code))


# ---------------- stored machine code ----------------
def cache_key(unit_sha, abi):
    return hashlib.sha256(unit_sha + ("|%d|%s|%s" % (TEMPLATE_VERSION, abi, platform.machine().lower())).encode("ascii")).digest()


def _seal(body, secret):
    if secret:
        return hmac.new(secret, body, hashlib.sha256).digest()
    return hashlib.sha256(body).digest()


def cache_pack(key, code, pmap, rel, secret=None):
    body = struct.pack("<III", len(pmap), len(rel), len(code))
    body += b"".join(struct.pack("<II", k, v) for k, v in sorted(pmap.items()))
    body += b"".join(struct.pack("<IB", p, k) for p, k in rel) + code
    return b"BLXN" + key + _seal(key + body, secret) + body


def cache_load(blob, key, secret=None, skip=()):
    """Return (code, pmap, rel) or None. Stored code is not trusted: the key and the seal must match.

    With a secret (kept outside the directory of the unit), the seal is a keyed digest:
    someone who can rewrite the stored file but does not hold the secret cannot make it load.
    """
    if len(blob) < 80 or blob[:4] != b"BLXN" or (blob[4:36] != key and "key" not in skip):
        return None
    body = blob[68:]
    if "seal" not in skip and not hmac.compare_digest(_seal(blob[4:36] + body, secret), blob[36:68]):
        return None
    npm, nrel, ncode = struct.unpack_from("<III", body, 0)
    if 12 + 8 * npm + 5 * nrel + ncode != len(body):
        return None
    pmap = dict(struct.unpack_from("<II", body, 12 + 8 * i) for i in range(npm))
    rel = [struct.unpack_from("<IB", body, 12 + 8 * npm + 5 * i) for i in range(nrel)]
    return bytes(body[12 + 8 * npm + 5 * nrel:]), pmap, rel


# ---------------- runner ----------------
U64 = ctypes.c_uint64


class _Mem(object):
    """Operating system memory: read/write regions and a write-then-execute code region."""

    def __init__(self):
        self.keep = []
        if os.name == "nt":
            self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self.k32.VirtualAlloc.restype = ctypes.c_void_p
            self.k32.VirtualAlloc.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32)
            self.k32.VirtualProtect.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32))
        else:
            self.libc = ctypes.CDLL(None, use_errno=True)

    def rw(self, size):
        size = (size + 0xFFFF) & ~0xFFFF
        if os.name == "nt":
            p = self.k32.VirtualAlloc(None, size, 0x3000, 0x04)
            if not p:
                raise core.Reject("limit.resources", "allocation of %d bytes failed" % size)
            return p
        try:
            m = mmap.mmap(-1, size)
        except (OSError, MemoryError, OverflowError, ValueError):
            raise core.Reject("limit.resources", "allocation of %d bytes failed" % size)
        self.keep.append(m)
        return ctypes.addressof(ctypes.c_char.from_buffer(m))

    def code(self, data):
        p = self.rw(len(data) + 4096)
        ctypes.memmove(p, data, len(data))
        size = (len(data) + 4096 + 0xFFFF) & ~0xFFFF
        if os.name == "nt":
            old = ctypes.c_uint32()
            if not self.k32.VirtualProtect(p, size, 0x20, ctypes.byref(old)):
                raise OSError("cannot make the code region executable")
        elif self.libc.mprotect(ctypes.c_void_p(p), ctypes.c_size_t(size), 5) != 0:
            raise OSError("cannot make the code region executable")
        return p


class _PortState(object):
    """The declared ports of the reference VM, without its instruction table."""


def default_ports(u, stdin=b""):
    vm = core.VM.__new__(core.VM)
    vm.unit, vm.G = u, u.G
    vm.granted = set(n for n, _t in u.ports)
    vm.files = {1: bytearray(), 2: bytearray()}
    vm.stdin, vm.stdin_pos, vm.clock_ns = bytes(stdin), 0, 1800000000 * 10 ** 9
    vm.host_calls = {}
    return vm


class Native(object):
    def __init__(self, u, ports=None, stdin=b"", unit_sha=None, cache_path=None, mutate=None, stack_cells=1 << 20, page_cap=core.LIMITS["run_pages"], context_file=None, cache_secret=None, cache_skip=()):
        abi = abi_name()
        if abi is None:
            raise OSError("native execution is not available on this system")
        self.u, self.abi = u, abi
        self.os = _Mem()
        if context_file:
            with open(context_file, "wb") as f:
                f.write(bytes(4096))
            self._cf = open(context_file, "r+b")
            self._cm = mmap.mmap(self._cf.fileno(), 4096)
            self.ctx = (U64 * 512).from_buffer(self._cm)
        else:
            self.ctx = (U64 * 512)()
        self.maxpages = min(u.mem_max, min(page_cap, core.LIMITS["run_pages"]))
        if u.mem_min > self.maxpages:
            raise core.Reject("limit.memory", "unit requires %d pages, limit is %d" % (u.mem_min, self.maxpages))
        size = u.G + self.maxpages * 65536
        self.membase = self.os.rw(size)
        ctypes.memmove(self.membase, u.data, len(u.data))
        self.mv = memoryview((ctypes.c_ubyte * size).from_address(self.membase)).cast("B")
        self.stack_cells = stack_cells
        self.ops = self.os.rw(8 * stack_cells + 65536)
        self.frames = self.os.rw((u.max_depth + 8) * FRAME)
        self.table = (U64 * (2 * max(1, len(u.table))))()
        self._host = ctypes.CFUNCTYPE(U64, ctypes.c_uint32, ctypes.c_void_p)(self._host_cb)
        self.cache = "off"
        got = None
        key = cache_key(unit_sha, abi) if unit_sha else None
        if cache_path and key and mutate is None and os.path.exists(cache_path):
            with open(cache_path, "rb") as f:
                got = cache_load(f.read(), key, cache_secret, cache_skip)
            self.cache = "used" if got else "rejected"
        if got is None:
            code, pmap, rel, self.stats = compile_unit(u, abi, mutate=mutate)
            if cache_path and key and mutate is None:
                with open(cache_path, "wb") as f:
                    f.write(cache_pack(key, code, pmap, rel, cache_secret))
                self.cache = "rebuilt" if self.cache == "rejected" else "written"
        else:
            code, pmap, rel = got
            self.stats = dict(instr=None, bytes=len(code))
        buf = bytearray(code)
        self.counters = (U64 * 512)()
        addr = {0: ctypes.addressof(self.table), 1: ctypes.cast(self._host, ctypes.c_void_p).value, 5: ctypes.addressof(self.counters)}
        for pos, kind in rel:
            struct.pack_into("<Q", buf, pos, addr[kind])
        self.pmap = pmap
        self.cbase = self.os.code(bytes(buf))
        types = u.types
        canon = [min(j for j in range(len(types)) if types[j] == types[t]) for t in range(len(types))]
        for i, e in enumerate(u.table):
            if e:
                self.table[2 * i] = self.cbase + pmap[u.procs[e - 1][0]]
                self.table[2 * i + 1] = canon[u.procs[e - 1][1]]
        self.entry = ctypes.CFUNCTYPE(U64, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(self.cbase)
        self.ports = ports if ports is not None else default_ports(u, stdin)
        self.host_sig = [(len(types[t][0]), len(types[t][1])) for _n, t in u.ports]
        self.ptype = dict((pc, t) for pc, t, _l, _n in u.procs)
        self.ctx[0] = u.G + u.mem_min * 65536
        self.ctx[3] = u.mem_min
        self.ctx[4] = self.maxpages
        self.ctx[6] = self.membase
        self.last_error = None

    def _host_cb(self, k, argsptr):
        try:
            self.ports.mem = self.mv[:self.ctx[0]]
            nin, nout = self.host_sig[k]
            args = [U64.from_address(argsptr + 8 * i).value for i in range(nin)]
            res = self.ports.host(k, args)
            for i, v in enumerate(res):
                U64.from_address(argsptr + 8 * i).value = v
        except Exception as e:
            nm = type(e).__name__
            if nm in ("Exit", "XExit"):
                self.ctx[5] = 0x10000 + (e.code & 0xFFFF)
            elif nm == "XStop":
                self.ctx[5] = e.code
            elif nm in ("ValueError", "IndexError"):
                self.ctx[5] = 102
            else:
                self.ctx[5] = 199
                self.last_error = "%s %s" % (nm, str(e)[:200])
        return 0

    def export(self, name):
        for n, idx in self.u.exports:
            if n == name:
                return self.u.procs[idx][0]
        raise KeyError(name)

    def call(self, pc, args, fuel=1 << 62):
        ops_base = self.ops + OFF_OPS
        fr_base = self.frames + OFF_FR
        for i, v in enumerate(args):
            U64.from_address(ops_base + 8 * i).value = v
        self.ctx[2] = ((self.u.max_depth + 1) & M32) | (self.u.max_depth << 32)
        self.ctx[5] = 0
        self.ctx[10] = fuel
        self.ctx[11] = ops_base + 8 * self.stack_cells
        self.ctx[14] = ops_base
        r = self.entry(ctypes.addressof(self.ctx), self.cbase + self.pmap[pc], ops_base + 8 * len(args), fr_base)
        if r:
            return "stop %d" % r
        nout = len(self.u.types[self.ptype[pc]][1])
        sp = self.ctx[7]
        return [U64.from_address(sp - 8 * (nout - i)).value for i in range(nout)]
