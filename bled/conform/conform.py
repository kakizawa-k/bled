#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""conform.py — 口の binary (BLEX 3) を、契約と図 (2 個で 1 つ) に、直に当てる検査。

  python -X utf8 conform.py <契約.json> <図.json> <口.blex> <lib の名前の表.json> <式の番号の表.json> [--common common.json] [-v]
  python -X utf8 conform.py --ops <dir>     (dir の下の <id>\\ に pair.contract.json・pair.figure.json・build\\mouth.blex・build\\lib.blex.names・exprno.json が在る形)

やる事 (実行はしない。DB も要らない):
  1. 口の binary を命令の列に解く (blex.py)。頭の指紋 (SHA-256)・式の表を見る。
  2. binary の手続きを、命令の意味と、共有の部品の約束だけで、記号のまま流して、「道」の集合に戻す (lift_bin.py)。
  3. 契約と図を、別の解釈器で、記号のまま流して、「道」の集合にする (lift_fig.py)。
  4. 2 と 3 を突き合わせる。道 = 分かれの条件と向き・繰り返し・門・式の呼び出し (どの式を・どの引数で・どの順に)・拒否 (状態 code・error code・文言)・
     入力の欄の読み方 (範囲を含む)・終わり方 (応答の組み立て・成功の状態 code)。**binary に在って契約と図に無い道・その逆、のどちらも落とす。**
     手続きは、名前でなく、呼ばれる順で対にする (binary の側は番地・図の側は名前。どちらも、機械が振る物)。
  5. 入口 (main): 経路の method と、経路の固定の部分が、契約の trigger と合う。
口の出し手 (emit_blex.py) は使わない。
終了コード: 0 = 合う / 1 = 合わない / 2 = この検査がまだ読めない形 (何が要るかを出す)。
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from bled.conform import lift_bin  # noqa: E402
from bled.conform import lift_fig  # noqa: E402
from bled.conform.aterm import Budget, NotModeled, rename_procs  # noqa: E402

COMMON_EXPR_NOS = {10: "c.ctx", 11: "c.audit_auth", 12: "c.audit_perm"}


def short(x, n=260):
    s = json.dumps(x, ensure_ascii=False, default=str)
    return s if len(s) <= n else s[:n] + "…"


def diff_paths(bp, fp):
    """道の集合の差を、人が読める行に。"""
    bs = {(a, e) for _d, a, e in bp}
    fs = {(a, e) for _d, a, e in fp}
    out = []
    only_b, only_f = sorted(bs - fs, key=repr), sorted(fs - bs, key=repr)
    for name, items, other in (("binary にだけ在る道", only_b, only_f), ("契約と図にだけ在る道", only_f, only_b)):
        for atoms, end in items[:2]:
            # 相手の側で、一番長く頭が合う道を探して、最初に違う所を出す
            best, bi = None, -1
            for oa, oe in other:
                i = 0
                while i < len(atoms) and i < len(oa) and atoms[i] == oa[i]:
                    i += 1
                if i > bi:
                    best, bi = (oa, oe), i
            if best is None:
                out.append("%s: %s → %s" % (name, short(atoms[-2:]), short(end)))
            else:
                a = atoms[bi] if bi < len(atoms) else ("(終わり)", end)
                b = best[0][bi] if bi < len(best[0]) else ("(終わり)", best[1])
                out.append("%s (頭から %d 個は合う)。ここで違う: こちら %s / 相手 %s" % (name, bi, short(a), short(b)))
    return out, len(only_b), len(only_f)


def check(contract, figure, raw, lib_names, exprno, common, budget=60000):
    """戻り = dict(verdict = ok / ng / unmodeled, errors = [...], need = [...], 数)。"""
    t0 = time.perf_counter()
    res = dict(verdict="ok", errors=[], need=[], paths_bin=0, paths_fig=0, procs=0)
    try:
        m = lift_bin.Mouth(raw, lib_names, exprno)
    except Exception as exc:
        res.update(verdict="ng", errors=["口の binary が読めない: %s" % exc])
        return res
    E = res["errors"]
    if not m.bx.sha_ok():
        E.append("頭の指紋 (SHA-256) が、中身と合わない")
    # 式の表: 番号 → 契約の式。引数の数が契約と同じ
    cex = {e["key"]: e for e in contract["exprs"]}
    for no, nargs in sorted(m.bx.exprs.items()):
        key = m.no2key.get(no)
        if key is None:
            if no not in COMMON_EXPR_NOS:
                E.append("口の式の表の番号 %d が、契約のどの式でもない" % no)
            continue
        if key not in cex:
            E.append("口の式の表の %d (%s) が、契約に無い" % (no, key))
        elif len(cex[key]["args"]) != nargs:
            E.append("式 %s の引数の数: 口の表 %d・契約 %d" % (key, nargs, len(cex[key]["args"])))
    # 入口
    mi = m.main_info()
    res["main_info"] = mi
    trig = contract["trigger"]
    if mi["method"] != trig.get("method"):
        E.append("経路の method: 口 %r・契約 %r" % (mi["method"], trig.get("method")))
    pieces = [x for x in re.split(r"\{[^}]*\}", trig.get("path", "")) if x]
    for lit in mi["literals"]:
        if not any(lit == p or lit == p.rstrip("/") or lit.rstrip("/") == p.rstrip("/") for p in pieces):
            E.append("口が比べる経路の文字列 %r が、契約の経路 %r の固定の部分に無い" % (lit, trig.get("path")))
    if pieces and not mi["literals"]:
        E.append("口が、経路の固定の部分を比べていない")
    if mi["handler"] is None:
        E.append("入口から、操作の手続きが呼ばれていない")
        res["verdict"] = "ng"
        return res
    try:
        pair = lift_fig.Pair(contract, figure, common)
        bord, ford = {}, {}
        queue = [(mi["handler"], None)]
        done = nextk = 0
        while queue:
            bh, fname = queue.pop(0)
            bp, bord = rename_procs(m.paths(bh, budget), bord)
            fp, ford = rename_procs(pair.paths(fname, budget), ford)
            res["paths_bin"] += len(bp)
            res["paths_fig"] += len(fp)
            res["procs"] += 1
            lines, nb, nf = diff_paths(bp, fp)
            if nb or nf:
                E.append("手続き %s: binary にだけ在る道 %d 本・契約と図にだけ在る道 %d 本" % ("(操作の本体)" if fname is None else "#%d" % done, nb, nf))
                E.extend("  " + x for x in lines)
                break                                           # 対が崩れたら、その先の手続きの対は当てにならない
            brev = {v[1]: k for k, v in bord.items()}
            frev = {v[1]: k for k, v in ford.items()}
            if set(brev) != set(frev):
                E.append("呼ぶ手続きの数が違う: binary %d・契約と図 %d" % (len(brev), len(frev)))
                break
            done += 1
            while nextk < len(brev):
                queue.append((brev[nextk], frev[nextk]))
                nextk += 1
    except NotModeled as exc:
        res["verdict"] = "unmodeled"
        res["need"].append(str(exc))
    except Budget as exc:
        res["verdict"] = "unmodeled"
        res["need"].append("%s。分かれの合流で、状態をまとめる作りが要る" % exc)
    if E:
        res["verdict"] = "ng"
    nproc = [pc for pc, _n, _a in m.ins if pc >= m.main_end]
    res["ins_total"] = len(m.ins)
    res["ins_procs"] = len(nproc)
    res["ins_seen"] = len(m.covered)
    res["covered"] = sorted(m.covered)
    res["sec"] = round(time.perf_counter() - t0, 4)
    return res


def load_op(d):
    d = Path(d)
    return (json.loads((d / "pair.contract.json").read_text(encoding="utf-8")), json.loads((d / "pair.figure.json").read_text(encoding="utf-8")),
            (d / "build" / "mouth.blex").read_bytes(), json.loads((d / "build" / "lib.blex.names").read_text(encoding="utf-8")),
            json.loads((d / "exprno.json").read_text(encoding="utf-8")))


def report(name, r, verbose=False):
    v = {"ok": "OK ", "ng": "NG ", "unmodeled": "未対応"}[r["verdict"]]
    cov = "%d / %d" % (r.get("ins_seen", 0), r.get("ins_procs", 0))
    print("%s %s  道 binary %d・契約と図 %d・手続き %d・見た命令 %s (手続きの中)・%.3f 秒" % (v, name, r["paths_bin"], r["paths_fig"], r["procs"], cov, r.get("sec", 0)))
    for x in r["errors"][: (40 if verbose else 6)]:
        print("    " + x)
    for x in r["need"]:
        print("    要る物: " + x)


def main(argv):
    verbose = "-v" in argv
    common_path = Path(argv[argv.index("--common") + 1]) if "--common" in argv else HERE.parent / "contract" / "common.json"
    common = json.loads(common_path.read_text(encoding="utf-8"))
    if "--ops" in argv:
        root = Path(argv[argv.index("--ops") + 1])
        only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
        cnt = {"ok": 0, "ng": 0, "unmodeled": 0}
        for d in sorted(root.iterdir()):
            if not (d / "pair.contract.json").exists() or not (d / "build" / "mouth.blex").exists():
                continue
            if only and d.name not in only:
                continue
            c, f, raw, names, exprno = load_op(d)
            r = check(c, f, raw, names, exprno, common)
            cnt[r["verdict"]] += 1
            report("%s %s" % (d.name, c["id"]), r, verbose)
        print("合う %d・合わない %d・まだ読めない %d" % (cnt["ok"], cnt["ng"], cnt["unmodeled"]))
        return 0 if cnt["ng"] == 0 and cnt["unmodeled"] == 0 else 1
    args = [a for a in argv if not a.startswith("-")]
    if "--common" in argv:
        args.remove(str(argv[argv.index("--common") + 1]))
    if len(args) != 5:
        print(__doc__)
        return 2
    c, f = (json.loads(Path(a).read_text(encoding="utf-8")) for a in args[:2])
    r = check(c, f, Path(args[2]).read_bytes(), json.loads(Path(args[3]).read_text(encoding="utf-8")), json.loads(Path(args[4]).read_text(encoding="utf-8")), common)
    report(Path(args[2]).name, r, True)
    return {"ok": 0, "ng": 1, "unmodeled": 2}[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
