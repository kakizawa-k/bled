"""rvlink.py -- lib を組む: bledlib の 27 手続き + A1・A2・A3 の file (rvlib_core / rvlib_meth / rvlib_app。無ければ飛ばす) の add(L) を全部呼び、
呼び出しの有向 graph で並べて (rvtest.sort_procs)、(binary, LibInfo) を返す。手続きの数・命令の列の大きさ・名前の重複も数える。
  link(mods=None, with_bledlib=True) -> (binary, LibInfo)       link_report() -> dict (数・大きさ・部品ごとの手続きの数)
python -X utf8 rvlink.py        で報告を出す
"""
from __future__ import annotations

import importlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.lib import rvtest  # noqa: E402

MODULES = ["bled.lib.rvlib_core", "bled.lib.rvlib_meth", "bled.lib.rvlib_app", "bled.lib.rvlib_re"]
MAX_PROCS = 160
MAX_CODE = 65536
MAX_PROCS_BUILD = 400      # D: prune 前 (全部の手続き) の上限。最終の lib (prune 後) の上限は MAX_PROCS


def load_modules(names=None):
    mods = []
    for n in names or MODULES:
        try:
            mods.append(importlib.import_module(n))
        except ModuleNotFoundError as e:
            if e.name != n:
                raise
    return mods


def build(mods=None, with_bledlib=True):
    from bled.lib import bledlib
    mods = load_modules() if mods is None else mods
    L = bledlib.build_lib() if with_bledlib else _empty()
    base = len(L.procs)
    owner = {}
    for m in mods:
        before = len(L.procs)
        m.add(L)
        for p in L.procs[before:]:
            owner[p.pname] = m.__name__
    names = [p.pname for p in L.procs]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError("手続きの名前が重複: " + ",".join(dup))
    if len(names) > MAX_PROCS_BUILD:
        raise ValueError("手続きが %d 個 (上限 %d): %s" % (len(names), MAX_PROCS_BUILD, {m: sum(1 for v in owner.values() if v == m) for m in set(owner.values())}))
    rvtest.sort_procs(L)
    return L, base, owner


def _empty():
    from bled.lib.blexdsl import LibBuilder
    L = LibBuilder()
    L.argv = None
    return L


def prune(L, roots):
    """roots (lcall される名前) から pcall で辿れる手続きだけ残す (使う物だけを持つ lib)"""
    by = {p.pname: p for p in L.procs}
    need, st = set(), [r for r in roots if r in by]
    while st:
        x = st.pop()
        if x in need:
            continue
        need.add(x)
        for ln in by[x].lines:
            t = ln.strip()
            if t.startswith("pcall "):
                st.append(t.split()[1])
    L.procs = [p for p in L.procs if p.pname in need]
    return len(by) - len(L.procs)


def link(mods=None, with_bledlib=True, max_code=MAX_CODE, roots=None):
    L, base, owner = build(mods, with_bledlib)
    if roots is not None:
        prune(L, roots)
    if len(L.procs) > MAX_PROCS:
        raise ValueError("lib の手続きが %d 個 (上限 %d)" % (len(L.procs), MAX_PROCS))
    b, info = L.build()
    clen = struct.unpack_from("<I", b, 16)[0]
    if clen > max_code:
        raise ValueError("lib の命令の列が %d byte (上限 %d)" % (clen, max_code))
    info.vs = True               # この lib を呼ぶ口は、data の先頭に VS (256 byte) を持つ
    return b, info


def link_report(mods=None, with_bledlib=True):
    L, base, owner = build(mods, with_bledlib)
    b, info = L.build()
    clen, dlen = struct.unpack_from("<II", b, 16)[0], struct.unpack_from("<I", b, 20)[0]
    per = {}
    for n in owner.values():
        per[n] = per.get(n, 0) + 1
    # 手続きごとの大きさ (PROC の頭の位置の差)
    pcs = [(lab, pc) for (lab, a, bb, pc) in L.asm.procs]
    pcs.sort(key=lambda x: x[1])
    sizes = {}
    for i, (lab, pc) in enumerate(pcs):
        end = pcs[i + 1][1] if i + 1 < len(pcs) else clen
        sizes[lab] = end - pc
    return dict(nprocs=len(L.procs), nbase=base, per_module=per, code_bytes=clen, data_bytes=dlen, sizes=sizes, owner=owner)


if __name__ == "__main__":
    r = link_report()
    print("手続き %d 個 (bledlib %d)・部品ごと %s・命令の列 %d byte (上限 %d)・data %d byte" % (r["nprocs"], r["nbase"], r["per_module"], r["code_bytes"], MAX_CODE, r["data_bytes"]))
    mine = {k: v for k, v in r["sizes"].items() if r["owner"].get(k)}
    for m in sorted(set(r["owner"].values())):
        print(m, "= %d byte" % sum(v for k, v in mine.items() if r["owner"][k] == m))
    if "-v" in sys.argv:
        for k, v in sorted(mine.items(), key=lambda x: -x[1])[:40]:
            print("  %5d  %s" % (v, k))
