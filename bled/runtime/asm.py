"""BLEX 1 の組み立て器 (assembler)。口の text → binary。形の定義 = FORMAT.md。
text の書き方:
  .id N / .stmt 番号 引数の数 / .data 名 "文字列" / .word 名 値 ... (u32 の little endian) / .buf 名 大きさ / .equ 名 値 / .region 大きさ
  label:          命令 [operand]   (operand = 数・名・名+数・label)       # 行の # から後ろは注釈
  .raw 値         code に 1 byte をそのまま置く (定義に無い命令の試験用)
"""
from __future__ import annotations

import hashlib
import re
import struct

OPS = {  # 名: (opcode, operand の種類)
    "jmp": (0x01, "j"), "jz": (0x02, "j"), "jnz": (0x03, "j"), "resp": (0x04, ""), "respdb": (0x05, ""),
    "push": (0x06, "u32"), "drop": (0x07, ""), "dup": (0x08, ""), "swap": (0x09, ""),
    "lget": (0x0A, "u8"), "lset": (0x0B, "u8"),
    "add": (0x0C, ""), "sub": (0x0D, ""), "mul": (0x0E, ""), "divu": (0x0F, ""), "remu": (0x10, ""),
    "and": (0x11, ""), "or": (0x12, ""), "xor": (0x13, ""), "shl": (0x14, ""), "shru": (0x15, ""), "rotr": (0x16, ""),
    "eq": (0x17, ""), "ltu": (0x18, ""), "eqz": (0x19, ""),
    "ld8": (0x1A, "u32"), "ld32": (0x1B, "u32"), "st8": (0x1C, "u32"), "st32": (0x1D, "u32"),
    "req": (0x1E, "u8"), "call": (0x1F, "u16"), "calld": (0x20, ""),
    "resc": (0x21, ""), "cpy": (0x22, ""), "meq": (0x23, ""), "txc": (0x24, ""), "txr": (0x25, ""), "callc": (0x26, "u16"),   # BLEX 2 (callc = call + 確定を同じ batch で)
    # BLEX 3 : MORE は 0x21 → 0x27 に移した。手続き = PROC (頭の印・nin nout) / PCALL (同じ file の手続き) / PRET / LCALL (共有の部品 lib の手続き)
    "more": (0x27, ""), "proc": (0x28, "p2"), "pcall": (0x29, "j"), "pret": (0x2A, ""), "lcall": (0x2B, "u16"),
}
KIND_LEN = {"": 0, "j": 2, "u8": 1, "u16": 2, "u32": 4, "p2": 2}
RES_IMPORT, RES_LIBD = 0xF000, 0xEFFF          # 式の表の予約の行 (FORMAT_blex3.md)
VSZ = 256   # lib を持つ口の data の先頭に、0 で始まる 256 byte の「実行の状態 VS」(番地 = LIBL = lib の data の長さ L) を置く。lib の手続きは `push LIBL+off` で読み書きする
HDR = 56
MAGIC = b"BLEX"


def header(mouth_id, region, code, data, stmts, ver=1, magic=MAGIC):
    """頭 (56 byte) + 式の表 + code + data。hash は頭の hash の欄を 0 にした全体の SHA-256。"""
    tab = b"".join(struct.pack("<HH", s, n) for s, n in stmts)
    h = magic + struct.pack("<HHIIII", ver, len(stmts), mouth_id, region, len(code), len(data)) + b"\0" * 32
    b = h + tab + code + data
    return rehash(b)


def rehash(b):
    """頭の hash の欄を、いまの中身で計算し直す (悪い binary を作る時に、hash 以外の誤りだけを残す為)"""
    z = b[:24] + b"\0" * 32 + b[56:]
    return z[:24] + hashlib.sha256(z).digest() + z[56:]


class LibInfo:
    """共有の部品 (lib) の輸出表: 名前 → (番号, nin, nout)・L (data の長さ)。assemble_lib が作る"""
    def __init__(self, procs, libdata, binary=None):
        self.procs = procs            # [(name, nin, nout)]
        self.libdata = libdata
        self.binary = binary
        self.by_name = {n: (i, a, b) for i, (n, a, b) in enumerate(procs)}


class Asm:
    def __init__(self, text, mouth_id=None, region=None, lib=None, libdata=None):
        self.mouth_id, self.region = mouth_id, region
        self.lib = lib                                   # LibInfo か None
        self.is_lib = False
        self.libdata = libdata if libdata is not None else (lib.libdata if lib else 0)
        self.extra_rows = []                             # .import / lcall の名前で足す行 (idx, nin, nout)
        self.procs = []                                  # [(label, nin, nout, pc)]
        self.stmts, self.sym, self.data, self.bufs, self.items = [], {}, bytearray(), [], []
        if lib is not None:                              # VS (口の data の先頭の 256 byte)。lib が VS を使う (info.vs) 時だけ
            if getattr(lib, 'vs', False):
                self.data = bytearray(VSZ)
            self.sym["LIBL"] = self.libdata
        for raw in text.split("\n"):                      # .libdata は他より先に読む (番地の基準)
            l = raw.split("#")[0].strip()
            if l.startswith(".libdata "):
                self.libdata = int(l[9:], 0)
        self._parse(text)

    def _val(self, expr, labels=None):
        total, sign = 0, 1
        for tok in re.findall(r"[+-]|[^+\-\s]+", expr):
            if tok in "+-":
                sign = 1 if tok == "+" else -1
                continue
            if re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", tok):
                v = int(tok, 0)
            elif tok in self.sym:
                v = self.sym[tok]
            elif labels is not None and tok in labels:
                v = labels[tok]
            else:
                raise KeyError("未定義の名: " + tok)
            total += sign * v
            sign = 1
        return total

    def _parse(self, text):
        for raw in text.split("\n"):
            line = raw.split("#")[0].strip() if '"' not in raw else raw.strip()
            if not line:
                continue
            if line.startswith(".id "):
                self.mouth_id = int(line[4:], 0)
            elif line.startswith(".region "):
                self.region = int(line[8:], 0)
            elif line.startswith(".stmt "):
                a, b = line[6:].split()
                self.stmts.append((int(a), int(b)))
            elif line.startswith(".libdata "):
                pass
            elif line.startswith(".import "):
                a, b, c = line[8:].split()
                self.extra_rows.append((int(a, 0), int(b, 0), int(c, 0)))
            elif line.startswith(".equ "):
                _, n, v = line.split(None, 2)
                self.sym[n] = self._val(v)
            elif line.startswith(".data "):
                m = re.match(r'\.data (\w+) "(.*)"\s*(#.*)?$', line)
                self.sym[m.group(1)] = self.libdata + len(self.data)
                self.data += m.group(2).encode("utf-8")
                while len(self.data) % 4:
                    self.data.append(0)
            elif line.startswith(".bytes "):
                parts = line.split()
                self.sym[parts[1]] = self.libdata + len(self.data)
                self.data += bytes.fromhex(parts[2]) if len(parts) > 2 else b""
                while len(self.data) % 4:
                    self.data.append(0)
            elif line.startswith(".word "):
                parts = line.split()
                self.sym[parts[1]] = self.libdata + len(self.data)
                for v in parts[2:]:
                    self.data += struct.pack("<I", int(v, 0) & 0xFFFFFFFF)
            elif line.startswith(".buf "):
                _, n, sz = line.split()
                self.bufs.append((n, int(sz, 0)))
            else:
                self.items.append(line)
        # buf は data の後ろ (4 byte に揃える)
        off = self.libdata + ((len(self.data) + 3) & ~3)
        for n, sz in self.bufs:
            self.sym[n] = off
            off += (sz + 3) & ~3
        if self.region is None:
            self.region = max(64, (off + 3) & ~3)

    def assemble(self):
        # 1 回目: label の位置
        labels, pos, insts = {}, 0, []
        for line in self.items:
            while True:
                m = re.match(r"(\w+):\s*(.*)$", line)
                if not m:
                    break
                labels[m.group(1)] = pos
                line = m.group(2)
            if not line:
                continue
            parts = line.split(None, 1)
            op = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""
            if op == ".raw":
                insts.append((op, arg, pos))
                pos += 1
                continue
            code, kind = OPS[op]
            insts.append((op, arg, pos))
            pos += 1 + KIND_LEN[kind]
        out = bytearray()
        for op, arg, p in insts:
            if op == ".raw":
                out.append(self._val(arg) & 0xFF)
                continue
            code, kind = OPS[op]
            out.append(code)
            if kind == "":
                continue
            if kind == "p2":                              # proc nin nout
                a, b = arg.split()
                out += bytes([int(a, 0) & 0xFF, int(b, 0) & 0xFF])
                self.procs.append((None, int(a, 0), int(b, 0), p))
                continue
            if op == "lcall" and self.lib is not None and arg.strip() in self.lib.by_name:
                idx, nin, nout = self.lib.by_name[arg.strip()]
                if (idx, nin, nout) not in self.extra_rows:
                    self.extra_rows.append((idx, nin, nout))
                out += struct.pack("<H", idx)
                continue
            v = self._val(arg, labels)
            out += {"j": struct.pack("<H", v & 0xFFFF), "u8": bytes([v & 0xFF]), "u16": struct.pack("<H", v & 0xFFFF), "u32": struct.pack("<I", v & 0xFFFFFFFF)}[kind]
        rows = list(self.stmts)
        for idx, nin, nout in self.extra_rows:
            rows.append((RES_IMPORT + idx, (nin << 8) | nout))
        if self.extra_rows or (self.libdata and not self.is_lib):
            rows.append((RES_LIBD, self.libdata // 4))
        lab_at = {}                                      # proc の名前 = 同じ位置の label
        for k, v in labels.items():
            lab_at.setdefault(v, k)
        self.procs = [(lab_at.get(pc), a, b, pc) for (_, a, b, pc) in self.procs]
        self.labels = labels
        return header(self.mouth_id, self.region, bytes(out), bytes(self.data), rows), len(insts)


def assemble(text, **kw):
    b, n = Asm(text, **kw).assemble()
    return b


def count_lines(text):
    return sum(1 for l in text.split("\n") if l.split("#")[0].strip())


def assemble_lib(text, mouth_id=0xF0000001):
    """共有の部品 (lib) を組む: 先頭は main (終わる命令の列)・その後ろに proc を並べる。data は領域の 0 番地から。
    戻り = (binary, LibInfo, Asm)。LibInfo.procs = [(名前 (proc と同じ位置の label)・nin・nout)] が libproc の番号の順。"""
    a = Asm(text, mouth_id=mouth_id)
    a.is_lib = True
    a.sym["LIBL"] = (len(a.data) + 3) & ~3             # lib の中から VS の番地 (= L) を引く名前
    b, n = a.assemble()
    procs = [(lab or ("p%d" % i), nin, nout) for i, (lab, nin, nout, pc) in enumerate(a.procs)]
    libdata = (len(a.data) + 3) & ~3
    return b, LibInfo(procs, libdata, b), a
