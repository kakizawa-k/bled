"""rvtest.py -- rv lib (Python の値の部品) の試験の道具 。
  build_lib(mods) -> (lib binary, LibInfo)           mods = [module ...] (各 module は add(L) を持つ)
  run_steps(mods, steps, region=0x10000, heap=0x8000, consts=None, init=True) -> Run
      steps = [(proc 名, [args]) ...]  args = ("i", n) 数 | ("p", bytes) bytes の番地 | ("pl", bytes) (番地, 長さ) の 2 つ | ("r", k) k 番目の結果の u32
      戻り値の数 (nout) ぶんだけ、結果が k = 0, 1, 2 ... の順に溜まる。
  Run.val(k) = k 番目の結果を handle として Python の値に戻す・Run.raw(k) = u32・Run.vs(name) = VS の欄・Run.mem = [LIBL, 領域の終わり) の dump
  dec(run_mem, handle) で任意の handle を Python の値に戻す。
参照の実装 refvm3 (Python) で走らせる。process は起こさない。
"""
from __future__ import annotations

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.runtime import asm  # noqa: E402
from bled.refvm import refvm as refvm3  # noqa: E402
from bled.lib.blexdsl import LibBuilder  # noqa: E402

VS = dict(hp=0, hend=4, exc=8, excv=12, ctx=16, status=20, dctx=24, hbase=28, hdr=32, w0=36, w1=40, w2=44, w3=48, w4=52, w5=56, w6=60)
NONE_OFF, FALSE_OFF, TRUE_OFF = 64, 80, 96


def sort_procs(L):
    """手続きを、呼ぶ側が先・呼ばれる側が後になる順に並べ替える (pcall だけを見る)。循環は例外。定義の順を保つ安定な並べ替え。"""
    names = [p.pname for p in L.procs]
    by = {p.pname: p for p in L.procs}
    deps = {}
    for p in L.procs:
        d = set()
        for ln in p.lines:
            s = ln.strip()
            if s.startswith("pcall "):
                d.add(s.split()[1])
        deps[p.pname] = d
    # callee は caller の後ろ。caller が全部先に出た callee だけを出す (Kahn)
    indeg = {n: 0 for n in names}
    for n, ds in deps.items():
        for c in ds:
            if c in indeg:
                indeg[c] += 1
    out, ready = [], [n for n in names if indeg[n] == 0]
    while ready:
        n = ready.pop(0)
        out.append(n)
        for c in sorted(deps[n], key=names.index):
            if c in indeg:
                indeg[c] -= 1
                if indeg[c] == 0:
                    ready.append(c)
    if len(out) != len(names):
        raise ValueError("呼び出しに循環が在る: " + ",".join(sorted(set(names) - set(out))[:10]))
    missing = {c for ds in deps.values() for c in ds} - set(names)
    if missing:
        raise ValueError("定義の無い手続きを pcall している: " + ",".join(sorted(missing)))
    L.procs = [by[n] for n in out]


def build_lib(mods):
    L = LibBuilder()
    L.argv = None
    for m in mods:
        m.add(L)
    sort_procs(L)
    return L.build()


class Run:
    def __init__(self, res, L, nres, vals_idx):
        self.res = res
        self.L = L
        self.mem = res["body"]
        self.nres = nres
        self.vals_idx = vals_idx
        self.ld = b""      # D: lib の data (番地 < L の text を読む為)

    @property
    def ok(self):
        return self.res["verify"] == (0, 0) and self.res["stop"] == 0

    def raw(self, k):
        return struct.unpack_from("<I", self.mem, self.vals_idx + 4 * k - self.L)[0]

    def val(self, k):
        return dec(self.mem, self.raw(k), self.L, self.ld)

    def vs(self, name):
        return struct.unpack_from("<I", self.mem, VS[name])[0]


def dec(mem, h, L, ld=b""):
    """handle → Python の値 (STR = str・LIST = list・DICT = dict・INT = int・DEC = ('DEC', text)・DT = ('DT', text)・SET = ('SET', [...])・FLOAT = ('FLOAT', ...))"""
    def rd(p, n):
        return bytes(mem[p - L:p - L + n]) if p >= L else bytes(ld[p:p + n])

    def u32(a):
        return struct.unpack_from("<I", mem, a - L)[0]

    def s32(a):
        return struct.unpack_from("<i", mem, a - L)[0]
    t = u32(h)
    if t == 1:
        return None
    if t == 2:
        return bool(u32(h + 4))
    if t == 3:
        return s32(h + 8)
    if t == 4:
        n, p = u32(h + 20), u32(h + 16)          # D: FLOAT = text (+16 = 番地・+20 = 長さ)
        return ("FLOAT", rd(p, n).decode("utf-8", "replace"))
    if t in (5, 8, 9):
        n, p = u32(h + 4), u32(h + 8)
        s = rd(p, n).decode("utf-8", "replace")
        return s if t == 5 else (("DEC" if t == 8 else "DT"), s)
    if t in (6, 10):
        n, p = u32(h + 4), u32(h + 12)
        items = [dec(mem, u32(p + 4 * i), L, ld) for i in range(n)]
        return items if t == 6 else ("SET", items)
    if t == 7:
        n, kp, vp = u32(h + 4), u32(h + 12), u32(h + 16)
        return {dec(mem, u32(kp + 4 * i), L, ld): dec(mem, u32(vp + 4 * i), L, ld) for i in range(n)}
    return ("?tag", t, h)


def run_steps(mods, steps, region=0x10000, heap=0x8000, init=True, fuel=30_000_000, lib=None):
    """lib = (binary, LibInfo) を渡せば build をしない (何回も流す時)"""
    binary, info = lib if lib is not None else build_lib(mods)
    consts, order = {}, []

    def cst(b):
        if b not in consts:
            consts[b] = "c%d" % len(consts)
            order.append(b)
        return consts[b]
    nres_max = 4 + sum(8 for _ in steps)
    lines = []
    if init and "rv_init" in info.by_name:
        lines += ["push HEAP", "push HEAP+%d" % heap, "push 0", "lcall rv_init"]
    nres = 0
    for name, args in steps:
        idx, nin, nout = info.by_name[name]
        n_in = 0
        for kind, v in args:
            if kind == "i":
                lines.append("push %d" % (v & 0xFFFFFFFF))
                n_in += 1
            elif kind == "p":
                lines.append("push %s" % cst(bytes(v) if not isinstance(v, str) else v.encode("utf-8")))
                n_in += 1
            elif kind == "pl":
                b = bytes(v) if not isinstance(v, str) else v.encode("utf-8")
                lines += ["push %s" % cst(b), "push %d" % len(b)]
                n_in += 2
            elif kind == "r":
                lines += ["push RES+%d" % (4 * v), "ld32 0"]
                n_in += 1
            else:
                raise ValueError(kind)
        if n_in != nin:
            raise ValueError("%s: 引数 %d 個を渡した (署名は nin = %d)" % (name, n_in, nin))
        lines.append("lcall %s" % name)
        for _ in range(nout):
            pass
        # 戻り値: 上から nout 個。stack の上 = 最後の戻り値。k = nres + (nout - 1 - 上からの位置) の順に溜める
        for j in range(nout - 1, -1, -1):
            lines += ["push RES+%d" % (4 * (nres + j)), "swap", "st32 0"]
        nres += nout
    lines += ["push 200", "push LIBL", "push HEAP+%d-LIBL" % heap, "resp"]
    text = [".id 9", ".region %d" % region]
    for b in order:
        text.append(".bytes %s %s" % (consts[b], b.hex()))
    text += [".buf RES %d" % (4 * max(nres, 1) + 16), ".buf HEAP %d" % heap, "main:"] + lines
    a = asm.Asm("\n".join(text), lib=info)
    mb, _ = a.assemble()
    res = refvm3.run(mb, refvm3.LibImage(binary), fuel)
    r = Run(res, info.libdata, nres, a.sym["RES"])
    r.asm = a
    _cs = 56 + 4 * struct.unpack_from("<H", binary, 6)[0] + struct.unpack_from("<I", binary, 16)[0]
    r.ld = bytes(binary[_cs:_cs + struct.unpack_from("<I", binary, 20)[0]])
    r.info = info
    return r
