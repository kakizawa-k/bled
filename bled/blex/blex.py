# -*- coding: utf-8 -*-
"""blex.py — 口の binary (BLEX 3) を、data として読む (命令の列を解く・組み直す)。
定義 = BLEX 1・2・3 の形式の仕様 (この木には入れていない。読んだだけ)。実行はしない。標準の library だけ。"""
import hashlib
import struct

OPS = {0x01: ("JMP", "H"), 0x02: ("JZ", "H"), 0x03: ("JNZ", "H"), 0x04: ("RESP", ""), 0x05: ("RESPDB", ""), 0x06: ("PUSH", "I"), 0x07: ("DROP", ""),
       0x08: ("DUP", ""), 0x09: ("SWAP", ""), 0x0A: ("LGET", "B"), 0x0B: ("LSET", "B"), 0x0C: ("ADD", ""), 0x0D: ("SUB", ""), 0x0E: ("MUL", ""),
       0x0F: ("DIVU", ""), 0x10: ("REMU", ""), 0x11: ("AND", ""), 0x12: ("OR", ""), 0x13: ("XOR", ""), 0x14: ("SHL", ""), 0x15: ("SHRU", ""),
       0x16: ("ROTR", ""), 0x17: ("EQ", ""), 0x18: ("LTU", ""), 0x19: ("EQZ", ""), 0x1A: ("LD8", "I"), 0x1B: ("LD32", "I"), 0x1C: ("ST8", "I"),
       0x1D: ("ST32", "I"), 0x1E: ("REQ", "B"), 0x1F: ("CALL", "H"), 0x20: ("CALLD", ""), 0x21: ("RESC", ""), 0x22: ("CPY", ""), 0x23: ("MEQ", ""),
       0x24: ("TXC", ""), 0x25: ("TXR", ""), 0x26: ("CALLC", "H"), 0x27: ("MORE", ""), 0x28: ("PROC", "BB"), 0x29: ("PCALL", "H"), 0x2A: ("PRET", ""),
       0x2B: ("LCALL", "H")}
CODE = {v[0]: k for k, v in OPS.items()}
SIZE = {"": 0, "B": 1, "H": 2, "I": 4, "BB": 2}
BINOPS = ("ADD", "SUB", "MUL", "DIVU", "REMU", "AND", "OR", "XOR", "SHL", "SHRU", "ROTR", "EQ", "LTU")


class BlexError(Exception):
    pass


class Blex:
    """口の binary 1 つ。ins = [(pc, 名前, operand の組)]。"""

    def __init__(self, raw):
        if len(raw) < 56 or raw[:4] != b"BLEX":
            raise BlexError("印が BLEX でない")
        self.raw = raw
        self.ver, self.nrows = struct.unpack_from("<HH", raw, 4)
        self.mouth_id, self.region, self.ncode, self.ndata = struct.unpack_from("<IIII", raw, 8)
        self.sha = raw[24:56]
        self.rows = [struct.unpack_from("<HH", raw, 56 + 4 * i) for i in range(self.nrows)]
        c0 = 56 + 4 * self.nrows
        if len(raw) != c0 + self.ncode + self.ndata:
            raise BlexError("全長が、頭の宣言と合わない")
        self.code = raw[c0:c0 + self.ncode]
        self.data = raw[c0 + self.ncode:]
        self.exprs = {no: n for no, n in self.rows if no < 0xEFFF}                 # 式の番号 → 引数の数
        self.imports = {no - 0xF000: (n >> 8, n & 0xFF) for no, n in self.rows if no >= 0xF000}   # lib の手続き → (nin, nout)
        self.L = next((n * 4 for no, n in self.rows if no == 0xEFFF), 0)
        self.ins = decode(self.code)

    def sha_ok(self):
        z = self.raw[:24] + b"\0" * 32 + self.raw[56:]
        return hashlib.sha256(z).digest() == self.sha


def decode(code):
    out, pc = [], 0
    while pc < len(code):
        op = code[pc]
        if op not in OPS:
            raise BlexError("定義に無い命令 0x%02X (pc %d)" % (op, pc))
        name, fmt = OPS[op]
        n = SIZE[fmt]
        if pc + 1 + n > len(code):
            raise BlexError("operand が、命令の列の外 (pc %d)" % pc)
        args = struct.unpack_from("<" + fmt, code, pc + 1) if fmt else ()
        out.append((pc, name, args))
        pc += 1 + n
    return out


def ins_len(name):
    return 1 + SIZE[OPS[CODE[name]][1]]


def encode(ins):
    """[(名前, operand の組)] → 命令の列 (飛び先は、もう番地に直してある事)。"""
    b = bytearray()
    for name, args in ins:
        b.append(CODE[name])
        fmt = OPS[CODE[name]][1]
        if fmt:
            b += struct.pack("<" + fmt, *args)
    return bytes(b)


def rebuild(bx, code=None, data=None, rows=None):
    """頭を作り直して、binary に組む (命令の列・data・式の表を差し替えた時)。SHA-256 も付け直す。"""
    code = bx.code if code is None else code
    data = bx.data if data is None else data
    rows = bx.rows if rows is None else rows
    head = b"BLEX" + struct.pack("<HH", bx.ver, len(rows)) + struct.pack("<IIII", bx.mouth_id, bx.region, len(code), len(data))
    body = b"".join(struct.pack("<HH", a, b) for a, b in rows) + code + data
    sha = hashlib.sha256(head + b"\0" * 32 + body).digest()
    return head + sha + body


def relocate(ins_labeled):
    """[(名前, operand の組, 飛び先の印か None)] の列を、番地に直して encode する。
    飛ぶ命令 (JMP・JZ・JNZ・PCALL) の operand は、列の中の位置 (index) で書く。"""
    pcs, pc = [], 0
    for name, _a in ins_labeled:
        pcs.append(pc)
        pc += ins_len(name)
    out = []
    for name, args in ins_labeled:
        if name in ("JMP", "JZ", "JNZ", "PCALL"):
            out.append((name, (pcs[args[0]],)))
        else:
            out.append((name, args))
    return encode(out)


def to_indexed(ins):
    """decode の結果 → [(名前, operand)] で、飛び先を「列の中の位置」に直した物 (編集しやすい形)。"""
    at = {pc: i for i, (pc, _n, _a) in enumerate(ins)}
    out = []
    for pc, name, args in ins:
        if name in ("JMP", "JZ", "JNZ", "PCALL"):
            out.append((name, (at[args[0]],)))
        else:
            out.append((name, args))
    return out
