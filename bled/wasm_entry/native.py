"""Template compiler from a verified unit to x86-64 machine code, and a runner.

One unit instruction becomes one fixed byte sequence. Values stay on a memory
stack (rdi), locals live in fixed frames (rsi), linear memory is one region
(rbx) and every address is range checked. Only baseline x86-64 and SSE2
instructions are emitted. Stop codes are the same as in the reference VM, plus
111 for a value stack overflow. Machine code can crash the process when a
template is wrong, so callers should run it in a child process.

Context block (rbp): +0 memory bytes, +8 saved rsp, +16 depth, +20 depth limit,
+24 pages, +32 page limit, +40 stop code set by a port, +48 memory base,
+56 final value stack pointer, +64 last procedure entered, +80 remaining fuel
(counted at procedure entry and at backward jumps), +88 value stack limit,
+96 and +104 scratch for the port call.
"""
import ctypes
import hashlib
import hmac
import mmap
import os
import platform
import struct

from . import _base as B
from . import core

TEMPLATE_VERSION = 18
M32 = 0xFFFFFFFF
M64 = (1 << 64) - 1
FRAME = 2112                    # bytes per frame of locals: holds LIMITS["frame_slots"] slots; not a multiple of a page, so frames of different depth do not line up
OFF_OPS = 0x400                 # the bottom of the value stack starts here inside its page, and
OFF_FR = 0x800                  # the first frame here: away from the first lines of the memory and of the context (same cache set otherwise)
assert 8 * core.LIMITS["frame_slots"] <= FRAME
CC = dict(b=2, ae=3, e=4, ne=5, be=6, a=7, s=8, p=10, np=11, l=12, ge=13)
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
TRAPS = (101, 102, 105, 106, 110, 111, 112, 113, 114, 115, 116, 117, 118)
PLAIN = ("JTAB", "LGET", "LSET", "PUSH", "PUSH64", "DROP", "DUP", "SWAP", "JMP", "JZ", "JNZ", "PROC", "PRET", "PCALL", "CALLI", "HOST", "DIVU", "REMU", "DIVS", "REMS",
         "DIVS64", "REMS64", "CLZ", "CTZ", "CLZ64", "CTZ64", "MSIZE", "MGROW", "FILL", "MOVE", "TRAP", "RESP")


_PUSH = bytes.fromhex(PUSH_A)
_POPREG = {bytes.fromhex(POP_A): "rax", bytes.fromhex(POP_C): "rcx", bytes.fromhex(POP_D): "rdx"}
_POPMEM = {"rax": bytes.fromhex(POP_A), "rcx": bytes.fromhex(POP_C), "rdx": bytes.fromhex(POP_D)}
_STORE = {"rax": bytes.fromhex("48 89 07 48 83 C7 08"), "r10": bytes.fromhex("4C 89 17 48 83 C7 08")}
_MOV = {("r10", "rax"): bytes.fromhex("49 89 C2"), ("rax", "r10"): bytes.fromhex("4C 89 D0"), ("rcx", "rax"): bytes.fromhex("48 89 C1"),
        ("rcx", "r10"): bytes.fromhex("4C 89 D1"), ("rdx", "rax"): bytes.fromhex("48 89 C2"), ("rdx", "r10"): bytes.fromhex("4C 89 D2")}
CACHED = set(BIN) | set(UN) | set(NOP) | set(LD) | set(ST) | set(B.FLOAT_OPS) | {
    "LGET", "LSET", "PUSH", "PUSH64", "DIVU", "REMU", "DIVS", "REMS", "DIVS64", "REMS64", "CLZ", "CTZ", "CLZ64", "CTZ64", "MSIZE", "MGROW", "FILL", "MOVE"}
SPECIAL = ("DROP", "DUP", "SWAP", "JZ", "JNZ", "JTAB")
K32, K64 = 0x80000000, 1 << 63
_SET_E, _SET_B = "0F 94 C0 0F B6 C0", "0F 92 C0 0F B6 C0"
IMM_OPS = {"ADD": ("05", 4, ""), "SUB": ("2D", 4, ""), "AND": ("25", 4, ""), "OR": ("0D", 4, ""), "XOR": ("35", 4, ""), "MUL": ("69 C0", 4, ""),
           "SHL": ("C1 E0", 1, ""), "SHRU": ("C1 E8", 1, ""), "SHRS": ("C1 F8", 1, ""), "ROTR": ("C1 C8", 1, ""),
           "EQ": ("3D", 4, _SET_E), "LTU": ("3D", 4, _SET_B)}
R_PUSH, R_POP = ("41 54", "41 55", "41 56", "41 57"), ("41 5C", "41 5D", "41 5E", "41 5F")
R_ZERO = ("45 31 E4", "45 31 ED", "45 31 F6", "45 31 FF")
R_GET, R_SET = ("4C 89 E0", "4C 89 E8", "4C 89 F0", "4C 89 F8"), ("49 89 C4", "49 89 C5", "49 89 C6", "49 89 C7")
REG_OPS = {"ADD": ("44 01", 0, ""), "SUB": ("44 29", 0, ""), "AND": ("4C 21", 0, ""), "OR": ("4C 09", 0, ""), "XOR": ("4C 31", 0, ""), "ADD64": ("4C 01", 0, ""),
           "SUB64": ("4C 29", 0, ""), "EQ": ("4C 39", 0, _SET_E), "LTU": ("4C 39", 0, _SET_B), "MUL": ("41 0F AF", 1, ""), "MUL64": ("49 0F AF", 1, "")}
MEM_OPS = {"ADD": ("03 86", ""), "SUB": ("2B 86", ""), "MUL": ("0F AF 86", ""), "AND": ("48 23 86", ""), "OR": ("48 0B 86", ""), "XOR": ("48 33 86", ""),
           "ADD64": ("48 03 86", ""), "SUB64": ("48 2B 86", ""), "MUL64": ("48 0F AF 86", ""), "EQ": ("48 3B 86", _SET_E), "LTU": ("48 3B 86", _SET_B)}


def d2b(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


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
        self.lab = {}
        self.rel = []
        self.tabs = []
        self.n = 0
        self.fuse = False
        self.push_end = -1
        self.cache = []         # registers that hold the top values of the value stack, deepest first: "r10", then "rax"
        self.cm = 0             # 0 plain bytes; 1 first bytes of an instruction that uses the cache; 2 its later bytes
        self.flush_pcs, self.drop_at, self.cur_pc = [], None, 0

    # The top one or two values of the value stack stay in registers along straight-line code.
    # Before a jump target, a jump, a call, a return or any instruction that works on the memory stack
    # directly, flush() writes them back, so every such point sees the plain memory form.
    def flush(self):
        if self.cache:          # numbered so that a test can leave one write-back out ("@DROPFLUSH") and see that the checks notice
            self.flush_pcs.append(self.cur_pc)
            if len(self.flush_pcs) == self.drop_at:
                self.cache = []
                return
        for r in self.cache:
            self.b += _STORE[r]
        self.cache = []

    def take_rax(self):
        if self.cache:
            src = self.cache.pop()
            if src != "rax":
                self.b += _MOV[("rax", src)]
        else:
            self.b += _POPMEM["rax"]

    def dup(self):
        c = self.cache
        if not c:
            self.b += bytes.fromhex("48 8B 47 F8")
            c.append("rax")
        elif c == ["rax"]:
            self.b += _MOV[("r10", "rax")]
            c[:] = ["r10", "rax"]
        elif c == ["r10"]:
            self.b += _MOV[("rax", "r10")]
            c.append("rax")
        else:
            self.b += _STORE["r10"] + _MOV[("r10", "rax")]

    def swap(self):
        c = self.cache
        if len(c) == 2:
            self.b += b"\x49\x92"
        elif c == ["rax"]:
            self.b += _MOV[("r10", "rax")] + _POPMEM["rax"]
            c[:] = ["r10", "rax"]
        elif c == ["r10"]:
            self.b += _POPMEM["rax"]
            c.append("rax")
        else:
            self.b += _POPMEM["rax"] + _MOV[("r10", "rax")] + _POPMEM["rax"]
            c[:] = ["r10", "rax"]

    def _enter(self, pops):
        c = self.cache
        keep = len(c) - min(len(pops), len(c))
        if keep == 2:
            self.b += _STORE["r10"] + _MOV[("r10", "rax")]
            c[:] = ["r10"]
        elif keep == 1 and c == ["rax"]:
            self.b += _MOV[("r10", "rax")]
            c[:] = ["r10"]
        for reg in pops:
            if c:
                src = c.pop()
                if src != reg:
                    self.b += _MOV[(reg, src)]
            else:
                self.b += _POPMEM[reg]

    def raw(self, hx):
        d = bytes.fromhex(hx)
        if self.cm:
            if self.cm == 1:
                pops = []
                while d[:7] in _POPREG:
                    pops.append(_POPREG[d[:7]])
                    d = d[7:]
                self._enter(pops)
                self.cm = 2
            if d[-7:] == _PUSH:
                self.b += d[:-7]
                self.cache.append("rax")
                return
        self.b += d

    def tab32(self, base, name):
        self.push_end = -1
        self.tabs.append((len(self.b), name, base))
        self.b += bytes(4)

    def i32(self, v):
        self.push_end = -1
        self.b += struct.pack("<I", v & M32)

    def i64(self, v):
        self.push_end = -1
        self.b += struct.pack("<Q", v & M64)

    def reloc(self, kind):
        self.push_end = -1
        self.rel.append((len(self.b), kind))
        self.b += bytes(8)

    def label(self, name):
        self.lab[name] = len(self.b)

    def new(self):
        self.n += 1
        return ("L", self.n)

    def _rel32(self, name):
        self.push_end = -1
        self.fix.append((len(self.b), name))
        self.b += bytes(4)

    def jmp(self, name):
        self.b.append(0xE9)
        self._rel32(name)

    def jcc(self, cc, name):
        self.b += bytes([0x0F, 0x80 | CC[cc]])
        self._rel32(name)

    def call(self, name):
        self.b.append(0xE8)
        self._rel32(name)

    def finish(self):
        for pos, name in self.fix:
            struct.pack_into("<i", self.b, pos, self.lab[name] - (pos + 4))
        for pos, name, base in self.tabs:
            struct.pack_into("<i", self.b, pos, self.lab[name] - base)
        return bytes(self.b)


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
    a.raw(uc + "C9")        # the second operand is looked at first: when both are not numbers, the second one is returned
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
    a.label(nan_x)          # an operand that is not a number is returned with its quiet bit set (as every arithmetic result must be)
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


LAST_FLUSH = []                 # the positions of the write-backs of the last compile (for the tests)
QUIET64 = "48 0F BA E8 33"      # set bit 51 of rax
QUIET32 = "0D 00 00 40 00"      # set bit 22 of eax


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
        a.raw("F2 0F 5A C9 66 0F 7E C9 81 E1 FF FF FF 7F 25 00 00 00 80 09 C8")
    a.jmp(done)
    a.label(big)            # a value with no fraction part is returned as is; one that is not a number gets its quiet bit set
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
    G = u.G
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
        a.raw("89 C1 48 83 E4 F0 48 83 EC 20 48 B8")      # the stack is put on a 16-byte boundary before the call that ends the process
        a.reloc(10)
        a.raw("FF 10")
        a.label("t120")
        a.raw("B8 78 00 00 00 48 8B 65 08")
        a.jmp("exit")
    else:
        a.raw("53 55 41 54 41 55 41 56 41 57 48 83 EC 08 48 89 FD 48 89 F0 48 89 D7 48 89 CE 48 8B 5D 30 48 89 65 08 FF D0 31 C0")
        a.label("exit")
        a.raw("48 89 7D 38 48 83 C4 08 41 5F 41 5E 41 5D 41 5C 5D 5B C3")
    for c in TRAPS + ((119,) if "@BALANCE" in mutate else ()):       # 119 exists only in the checking build, so the normal build keeps its bytes
        a.label("t%d" % c)
        a.raw("B8")
        a.i32(c)
        a.raw("48 8B 65 08")
        a.jmp("exit")
    a.label("tdyn")
    a.raw("8B 45 28 48 8B 65 08")
    a.jmp("exit")

    def ea(size, arg):
        a.raw("41 B8")
        a.i32(arg)
        a.raw("4C 01 C0 48 8D 50 %02X 48 3B 55 00" % size)
        a.jcc("a", "t102")

    def mem(size, arg, tmpl):
        """The range check of a memory access with the constant offset folded into the addressing; returns the bytes of the access itself."""
        if "@NOEA" in mutate or arg + size >= 0x7FFFFFFF:
            ea(size, arg)
            return tmpl
        if arg + size < 128:
            a.raw("48 8D 50 %02X" % (arg + size))
        else:
            a.raw("48 8D 90")
            a.i32(arg + size)
        a.raw("48 3B 55 00")
        a.jcc("a", "t102")
        d = bytes.fromhex(tmpl)
        if arg == 0:
            return tmpl
        if arg < 128:
            d = d[:-2] + bytes([d[-2] | 0x40, d[-1], arg])
        else:
            d = d[:-2] + bytes([d[-2] | 0x80, d[-1]]) + struct.pack("<I", arg)
        return " ".join("%02X" % b_ for b_ in d)

    def fuel():
        a.raw(mutate.get("@FUEL", FUEL))
        a.jcc("s", "t101")
    targets = set(pinfo)
    for op_, arg_, _ln in ins.values():
        nm_ = B.OPS[op_][0]
        if nm_ in ("JMP", "JZ", "JNZ"):
            targets.add(arg_)
        elif nm_ == "JTAB":
            targets.update(arg_)
    caching = "@NOFUSE" not in mutate and "@COUNT" not in mutate
    pcs = sorted(ins)
    names = [B.OPS[ins[p][0]][0] for p in pcs]
    lts, gts = ["XOR", "SWAP", None, "XOR", "SWAP", "LTU"], ["XOR", "SWAP", None, "XOR", "LTU"]
    # The (up to four) most used locals of each procedure live in r12..r15. A procedure saves the registers it
    # uses on entry and restores them on return, so a caller's locals survive calls.
    regmap = {}
    if caching and "LGET" not in mutate and "LSET" not in mutate and "@NOREG" not in mutate:
        cur_, use = None, {}
        for p_, nm_ in zip(pcs + [None], names + ["PROC"]):
            if nm_ == "PROC":
                if cur_ is not None:
                    top = [k for k in sorted(use, key=use.get, reverse=True) if use[k] >= 3][:4]
                    regmap[cur_] = dict((k, r) for r, k in enumerate(top))
                cur_, use = p_, {}
            elif nm_ in ("LGET", "LSET") and cur_ is not None:
                use[ins[p_][1]] = use.get(ins[p_][1], 0) + 1
    rm = {}

    def signed_compare(i):
        """A signed comparison arrives as constant, XOR, SWAP, constant, XOR, [SWAP,] LTU: emit one compare for the whole run."""
        nm = names[i]
        if nm not in ("PUSH", "PUSH64") or ins[pcs[i]][1] != (K64 if nm == "PUSH64" else K32):
            return None
        for pat, cc in ((lts, "9C"), (gts, "9F")):
            n = len(pat) + 1
            seq = names[i + 1:i + n]
            if len(seq) != n - 1 or any(x != y for x, y in zip(seq, pat) if y is not None):
                continue
            if seq[2] != nm or ins[pcs[i + 3]][1] != ins[pcs[i]][1]:
                continue
            if any(pcs[i + j] in targets for j in range(1, n)) or any(x in mutate for x in seq) or nm in mutate:
                continue
            return ("48 39 C8 " if nm == "PUSH64" else "39 C8 ") + "0F " + cc + " C0 ", n
        return None
    # switches for finding a fault: each one turns one part off; "@RANGE": "lo,hi" keeps the register forms only for procedures lo <= n < hi
    nosc, noimm, nomem = "@NOSC" in mutate, "@NOIMM" in mutate, "@NOMEM" in mutate
    a.drop_at = int(mutate["@DROPFLUSH"]) if "@DROPFLUSH" in mutate else None
    LAST_FLUSH[:] = [a.flush_pcs]
    caching0 = caching
    pord = dict((p_, k_) for k_, p_ in enumerate(sorted(pinfo)))
    pnout = dict((p_[0], len(u.types[p_[1]][1])) for p_ in u.procs)
    bal_d = bal_nin = 0
    bal_on = "@BALANCE" in mutate
    lo_, hi_ = [int(x_) for x_ in mutate["@RANGE"].split(",")] if "@RANGE" in mutate else (0, len(pord) + 1)
    skip_n = 0
    for i, pc in enumerate(pcs):
        op, arg, ln = ins[pc]
        name = names[i]
        a.cm = 0
        if pc in targets:
            a.flush()           # belongs to the path that falls into this place, so it is numbered under the instruction before
        a.cur_pc = pc
        a.label(("pc", pc))
        if bal_on and pc in targets and name != "PROC":       # checking build: the value stack does not go below the entry of the procedure minus its arguments, or stop 119
            a.raw("48 8B 0C 24 48 81 E9 " + " ".join("%02X" % b_ for b_ in struct.pack("<i", 8 * bal_nin)) + " 48 39 CF")
            a.jcc("b", "t119")
        if skip_n:
            skip_n -= 1
            continue
        if name == "PROC":
            caching = caching0 and lo_ <= pord[pc] < hi_
        sc = signed_compare(i) if caching and not nosc else None
        if "@COUNT" in mutate:                   # measuring build: count executions per instruction kind (index 300 = a fused signed comparison)
            a.b += b"\x49\xBB"
            a.reloc(5)
            a.b += b"\x49\xFF\x83" + struct.pack("<I", 8 * (300 if sc is not None else op))
        if sc is not None:
            a.cm = 1
            a.raw(POP_C + POP_A + sc[0] + SETB + PUSH_A)
            skip_n = sc[1] - 1
            continue
        if caching and i + 1 < len(pcs) and pcs[i + 1] not in targets and name not in mutate and names[i + 1] not in mutate:
            nx = names[i + 1]
            if name == "PUSH" and nx in IMM_OPS and not noimm:          # a constant followed by an operation: use the immediate form
                pre, k, post = IMM_OPS[nx]
                a.cm = 1
                a.raw(POP_A + pre)
                if k == 4:
                    a.i32(arg)
                else:
                    a.raw("%02X" % (arg & 31))
                a.raw(post + PUSH_A)
                skip_n = 1
                continue
            if name == "LGET" and arg in rm and nx in REG_OPS and not nomem:
                pre, kind, post = REG_OPS[nx]
                a.cm = 1
                a.raw(POP_A + pre + " %02X " % ((0xC4 + rm[arg]) if kind else (0xC0 | ((4 + rm[arg]) << 3))) + post + PUSH_A)
                skip_n = 1
                continue
            if name == "LGET" and arg not in rm and nx in MEM_OPS and not nomem:          # a local followed by an operation: read the local as the second operand
                pre, post = MEM_OPS[nx]
                a.cm = 1
                a.raw(POP_A + pre)
                a.i32(8 * arg)
                a.raw(post + PUSH_A)
                skip_n = 1
                continue
            if name in ("EQZ", "EQ", "LTU") and nx in ("JZ", "JNZ") and "@NOCB" not in mutate:      # a comparison followed by a branch: one compare and one conditional jump
                arg2, pc2 = ins[pcs[i + 1]][1], pcs[i + 1]
                if name == "EQZ":               # "is zero" then "jump if not zero" is "jump if zero", and the other way round
                    if arg2 <= pc2:
                        fuel()
                    a.take_rax()
                    a.flush()
                    a.raw("48 85 C0")
                    a.jcc("ne" if nx == "JZ" else "e", ("pc", arg2))
                    skip_n = 1
                    continue
                if arg2 > pc2:                  # forward only: a backward branch counts the instruction budget first, and that changes the flags
                    a.cm = 1
                    a.raw(POP_C + POP_A + "48 39 C8")
                    if a.cache:
                        raise AssertionError("cache not empty before a fused branch")
                    a.jcc({"EQ": ("e", "ne"), "LTU": ("b", "ae")}[name][0 if nx == "JNZ" else 1], ("pc", arg2))
                    skip_n = 1
                    continue
        if name in mutate or not caching or name not in CACHED:
            if name in mutate or not caching or name not in SPECIAL:
                a.flush()
        else:
            a.cm = 1
        if name in mutate:
            a.raw(mutate[name])
        elif name == "JTAB":
            if any(t <= pc for t in arg):
                fuel()
            a.take_rax()
            a.flush()
            a.raw("48 3D")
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
        elif name == "LGET" and arg in rm:
            a.raw(R_GET[rm[arg]] + PUSH_A)
        elif name == "LSET" and arg in rm:
            a.raw(POP_A + R_SET[rm[arg]])
        elif name == "LGET":
            a.raw("48 8B 86")
            a.i32(8 * arg)
            a.raw(PUSH_A)
        elif name == "LSET":
            a.raw(POP_A + "48 89 86")
            a.i32(8 * arg)
        elif name == "PUSH":
            a.raw("B8")
            a.i32(arg)
            a.raw(PUSH_A)
        elif name == "PUSH64":
            a.raw("48 B8")
            a.i64(arg)
            a.raw(PUSH_A)
        elif name == "DROP":
            if a.cache:
                a.cache.pop()
            else:
                a.raw("48 83 EF 08")
        elif name == "DUP":
            if caching:
                a.dup()
            else:
                a.raw("48 8B 47 F8" + PUSH_A)
        elif name == "SWAP":
            if caching:
                a.swap()
            else:
                a.raw("48 8B 47 F8 48 8B 4F F0 48 89 4F F8 48 89 47 F0")
        elif name == "JMP":
            if arg <= pc:
                fuel()
            a.jmp(("pc", arg))
        elif name in ("JZ", "JNZ"):
            if arg <= pc:
                fuel()
            a.take_rax()
            a.flush()
            a.raw("48 85 C0")
            a.jcc("e" if name == "JZ" else "ne", ("pc", arg))
        elif name in LD:
            a.raw(POP_A)
            a.raw(mem(LD[name][0], arg, LD[name][1]) + PUSH_A)
        elif name in ST:
            a.raw(POP_C + POP_A)
            a.raw(mem(ST[name][0], arg, ST[name][1]))
        elif name == "PROC":
            nin, cnt = pinfo[pc]
            rm = regmap.get(pc, {}) if caching else {}
            for r_ in range(len(rm)):
                a.raw(R_PUSH[r_])
            for k_, r_ in rm.items():
                if k_ >= nin:
                    a.raw(R_ZERO[r_])
            a.raw("C7 45 40")
            a.i32(pc)
            fuel()
            a.raw("48 3B 75 70")          # depth bound: the frame pointer against the address of the last allowed frame (context +112)
            a.jcc("ae", "t110")
            if "@STACK" not in mutate:
                a.raw("48 8D 87")
                a.i32(8 * (maxh.get(pc, 0) + 2))
                a.raw("48 3B 45 58")
                a.jcc("a", "t111")
            a.raw("48 81 C6")
            a.i32(FRAME)
            if cnt:
                a.raw("31 C0 48 8D 96")
                a.i32(8 * nin)
                a.raw("B9")
                a.i32(cnt)
                top = a.new()
                a.label(top)
                a.raw("48 89 02 48 83 C2 08 FF C9")
                a.jcc("ne", top)
            if "@BALANCE" in mutate:        # checking build: remember the top of the value stack at the entry of the procedure
                a.raw("57")
                bal_d = 8 * (pnout[pc] - nin)
                bal_nin = nin
        elif name == "PRET":
            if "@BALANCE" in mutate:        # checking build: top at the return = top at the entry - arguments + results, or stop 118
                a.raw("59 48 81 C1 " + " ".join("%02X" % b_ for b_ in struct.pack("<i", bal_d)) + " 48 39 F9")
                a.jcc("ne", "t118")
            a.raw("48 81 EE")
            a.i32(FRAME)
            for r_ in range(len(rm) - 1, -1, -1):
                a.raw(R_POP[r_])
            a.raw("C3")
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
            nin, nout = len(types[u.ports[arg][1]][0]), len(types[u.ports[arg][1]][1])
            a.raw("48 81 EF")
            a.i32(8 * nin)
            if abi == "image":
                a.call(("port", arg))
                a.raw("48 81 C7")
                a.i32(8 * nout)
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
            a.i32(8 * nout)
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
            a.raw("4C 8D 0C 08 4C 3B 4D 00")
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
            a.raw("4C 8D 0C 08 4C 3B 4D 00")
            a.jcc("a", "t102")
            a.raw("4C 8D 0C 0A 4C 3B 4D 00")
            a.jcc("a", "t102")
            a.raw("48 01 D8 48 01 DA 48 85 C9")
            a.jcc("e", done)
            a.raw("48 39 D0")
            a.jcc("a", back)
            a.label(fwd)
            a.raw("44 8A 02 44 88 00 48 FF C0 48 FF C2 48 FF C9")
            a.jcc("ne", fwd)
            a.jmp(done)
            a.label(back)
            a.raw("44 8A 44 0A FF 44 88 44 08 FF 48 FF C9")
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
    a.cm = 0
    a.flush()
    if emit_ports is not None:
        emit_ports(a, u)
    code = a.finish()
    return code, {pc: a.lab[("pc", pc)] for pc in pinfo}, list(a.rel), dict(instr=len(ins), bytes=len(code))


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
        except (OSError, ValueError, OverflowError, MemoryError):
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
        self.maxpages = min(u.mem_max, page_cap)
        if u.mem_min > self.maxpages or len(u.data) > u.G + u.mem_min * 65536:
            raise core.Reject("limit.memory", "more pages than this run allows")
        size = u.G + self.maxpages * 65536
        self.membase = self.os.rw(size)
        ctypes.memmove(self.membase, u.data, len(u.data))
        self.mv = memoryview((ctypes.c_ubyte * size).from_address(self.membase)).cast("B")
        self.stack_cells = stack_cells
        self.ops = self.os.rw(8 * stack_cells + 131072 + 4096) + 65536 + OFF_OPS        # 64 KiB of spare space below the value stack (a broken unit that pops too much is stopped by the checking build before it leaves that space)
        self.frames = self.os.rw((u.max_depth + 8) * FRAME + 4096) + OFF_FR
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
        self.counters = (U64 * 512)()            # filled only by a build made with the "@COUNT" option: executions per instruction kind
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
            self.ports.mem = self.mv[:self.ctx[0]]          # ports see the current pages only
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
        for i, v in enumerate(args):
            U64.from_address(self.ops + 8 * i).value = v
        self.ctx[2] = 0xFFFFFFFF | (self.u.max_depth << 32)
        self.ctx[14] = self.frames + (self.u.max_depth + 1) * FRAME
        self.ctx[5] = 0
        self.ctx[10] = fuel
        self.ctx[11] = self.ops + 8 * self.stack_cells
        r = self.entry(ctypes.addressof(self.ctx), self.cbase + self.pmap[pc], self.ops + 8 * len(args), self.frames)
        if r:
            return "stop %d" % r
        nout = len(self.u.types[self.ptype[pc]][1])
        sp = self.ctx[7]
        return [U64.from_address(sp - 8 * (nout - i)).value for i in range(nout)]
