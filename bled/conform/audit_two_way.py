#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_two_way.py — DB の更新と監査の記録を、1 つの契約から、両方向に突き合わせる検査 (線 V5・特許の候補 2)。

  python -X utf8 audit_two_way.py                 線 V5 を全部流す (正しい対・破れの再現・検査に誤りを入れた版)
  python -X utf8 audit_two_way.py --one <dir>     1 つの操作 (pair.contract.json・pair.figure.json・build\\mouth.blex …) の条件と結果を出す
  python -X utf8 audit_two_way.py --json out\\v5.json

1 つの契約 (約束の部分) から導く条件 (conditions):
  (i)  **この監査を書く根拠が在るか**: 監査の式 A を呼ぶ道では、その前に、
         (i-門)  その操作の権限の門を、全部、通っている
         (i-前)  A の `after` に挙がる式を、全部、呼んでいる
         (i-行)  `after` で rows = true の式は、「行を返した・書いた」向きの分かれを通っている (0 行の時と違う向きに進んでいる)
  (ii) **成功した更新に、要る監査が残るか**: 成功で終わる道で、`audit_need` を持つ書く式 W を呼んだら (その道が「W は 0 行だった」と言う時を除く)、
         その後で、その種類を出す監査の式 (audit_emit) を呼んでいる。
         (ii-枝) 成功の枝 (by = ok) が監査の種類を言うなら、成功で終わる道は、その種類を出す監査の式を呼ぶ (書く式が 0 行だった道を除く)。
当てる相手は 2 つ: 契約の流れの部分 (lift_fig) と、口の binary (lift_bin)。どちらも、呼ぶ手続きの中を、その場に展開した「操作 1 本の道」にしてから当てる。
実行はしない。DB も要らない。口の出し手は使わない。
"""
from __future__ import annotations

import copy
import json
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from bled.conform import conform  # noqa: E402
from bled.conform import lift_bin  # noqa: E402
from bled.conform import lift_fig  # noqa: E402
from bled.conform.aterm import Budget, NotModeled, enumerate_paths, freeze  # noqa: E402

BASE_GATE_KINDS = ("login", "public", "credential", "job_ticket", "operator")     # 土台 (入口) が見る門。口の流れには出ない
COMMON_AUDIT = ("?11", "?12", "c.audit_auth", "c.audit_perm")                      # 共通の、拒否の監査の式 (口の式の表の 11・12 番)
BUDGET = 120000


# ------------------------------------------------------------------ 操作 1 本の道 (手続きを、その場に展開する)
class FRunW(lift_fig.FRun):
    def e(self, ir):
        if ir[0] != "callfn":
            return super().e(ir)
        name = ir[1]
        if name not in self.p.procs:
            raise NotModeled("流れに無い手続き %s を呼ぶ" % name)
        vals = [self.e(a) for a in ir[2]]
        self.atom("pcall", name, tuple(freeze(v) for v in vals))
        ch = FRunW(self.p, name, self.d)
        ch.atoms = self.atoms
        params, body = self.p.procs[name]
        for nm, v in zip(params, vals):
            ch.env[nm] = v
        try:
            ch.block(body)
        except lift_fig.Ret as r:
            return r.val
        except (lift_fig.Brk, lift_fig.Cont):
            raise NotModeled("繰り返しの外の break / continue")
        return ("c", None)


class RunW(lift_bin.Run):
    def pcall(self, target):
        m = self.m
        if target not in m.procs:
            raise NotModeled("PCALL の先が、手続きの頭でない")
        nin = m.procs[target][0]
        args = [self.stack.pop() for _ in range(nin)][::-1]
        if self.exc != 0:
            self.stack.append(("h", ("dead",)))
            return
        self.atom("pcall", target, tuple(freeze(self.A(x)) for x in args))
        ch = RunW(m, target, self.d)
        ch.stack = list(args)
        ch.atoms = self.atoms
        _atoms, end = ch.go1()
        if ch.status is not None:
            self.status = ch.status
        if end[0] == "ret":
            self.stack.append(("h", end[1]))
        else:
            self.exc, self.sym_type, self.excv = ch.exc, ch.sym_type, ch.excv
            self.stack.append(("h", ("dead",)))


def flow_paths(contract, figure, common, budget=BUDGET):
    pair = lift_fig.Pair(contract, figure, common)
    return enumerate_paths(lambda d: FRunW(pair, None, d).go(), budget)


def mouth_paths(raw, lib_names, exprno, budget=BUDGET):
    m = lift_bin.Mouth(raw, lib_names, exprno)
    h = m.main_info()["handler"]
    if h is None:
        raise NotModeled("入口から、操作の手続きが呼ばれていない")
    return enumerate_paths(lambda d: RunW(m, h, d).go(), budget)


# ------------------------------------------------------------------ 契約 → 条件
def conditions(contract, figure):
    """契約 (約束の部分) から、両方向の条件を導く。門の番号 (流れの門の段の並び) だけ、流れの部分の authz の段から取る。"""
    audits, needs = {}, {}
    for e in contract["exprs"]:
        if e["rw"] == "a":
            audits[e["key"]] = dict(after=[(x["expr"], bool(x["rows"])) for x in e["after"] if not x["expr"].startswith("c.")], emit=list(e["audit_emit"]))
        if e["audit_need"]:
            needs[e["key"]] = list(e["audit_need"])
    authz = next((s for s in figure["main"]["steps"] if s.get("op") == "authz"), None)
    glist = list(authz["gates"]) if authz else []
    missing = [g["key"] for g in contract["gates"] if g["kind"] not in BASE_GATE_KINDS and g["key"] not in glist]
    ok_kinds = sorted({b["audit"] for b in contract["branches"] if b["by"] == "ok" and b.get("audit")})
    writes = [e["key"] for e in contract["exprs"] if e["rw"] == "w"]
    none_ok = any(b["by"] == "ok" and b.get("effect") == "none" for b in contract["branches"])
    return dict(audits=audits, needs=needs, gates=glist, gates_not_in_flow=missing, ok_kinds=ok_kinds, writes=writes, none_ok=none_ok)


def vacuous(cond):
    return not cond["audits"] and not cond["needs"] and not cond["ok_kinds"]


# ------------------------------------------------------------------ 「0 行だった時」の向き
UNK, POS, ROW = object(), object(), object()


def ev(t, X, n):
    """値 t を、「式 X の答えが n 行 (n = 0 か、1 行以上)」として読む。読めなければ UNK。"""
    if not isinstance(t, tuple) or not t:
        return UNK
    k = t[0]
    if k == "c":
        return t[1]
    if k == "exec":
        return (0 if n == 0 else POS) if t[1] == X else UNK
    if k == "int":
        return ev(t[1], X, n)
    if k == "rows":
        return ([] if n == 0 else [ROW]) if t[1] == X else UNK
    if k in ("first", "col0"):
        v = ev(t[1], X, n)
        if v == []:
            return None
        return ROW if (k == "first" and v == [ROW]) else UNK
    if k in ("ga", "gi") and isinstance(t[1], tuple) and t[1][:1] == ("dict",):
        want = ("c", t[2]) if k == "ga" else t[2]
        for kk, vv in t[1][1]:
            if kk == want:
                return ev(vv, X, n)
        return UNK
    if k == "bool":
        v = evc(t[1], X, n)
        return UNK if v is UNK else (v != t[2])
    return UNK


def evc(core, X, n):
    """分かれの条件 core が、「X が n 行」の時に、成り立つか。読めなければ UNK。"""
    if not isinstance(core, tuple) or not core:
        return UNK
    k = core[0]
    if k == "isnone":
        v = ev(core[1], X, n)
        return UNK if v is UNK else (v is None)
    if k == "truthy":
        v = ev(core[1], X, n)
        if v is UNK:
            return UNK
        return True if (v is POS or v is ROW) else bool(v)
    if k == "cmp":
        op, a, b = core[1], ev(core[2], X, n), ev(core[3], X, n)
        if a is UNK or b is UNK or a is ROW or b is ROW:
            return UNK
        if a is POS or b is POS:
            other = b if a is POS else a
            if other is POS or isinstance(other, bool) or other != 0:
                return UNK
            if b is POS:                                        # 0 op POS → POS (逆の op) 0
                op = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(op, op)
            return {"==": False, "!=": True, ">": True, ">=": True, "<": False, "<=": False}.get(op, UNK)
        if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, int) or not isinstance(b, int):
            return UNK
        return {"==": a == b, "!=": a != b, ">": a > b, ">=": a >= b, "<": a < b, "<=": a <= b}.get(op, UNK)
    return UNK


def has_rows(atoms, X):
    """この並びの中に、「X は 1 行以上だった」と言う分かれが在るか (0 行の時とは違う向きに進んでいる)。"""
    for a in atoms:
        if a[0] == "if":
            e0 = evc(a[1], X, 0)
            if e0 is not UNK and a[2] != e0:
                return True
        elif a[0] == "loop" and a[2] is True and isinstance(a[1], tuple) and a[1][:1] == ("iter",) and ev(a[1][1], X, 0) == []:
            return True
    return False


def zero_rows(atoms, X):
    """この並びの中に、「X は 0 行だった」と言う分かれが在るか (1 行以上の時とは違う向きに進んでいる)。"""
    for a in atoms:
        if a[0] == "if":
            e1 = evc(a[1], X, 1)
            if e1 is not UNK and a[2] != e1:
                return True
    return False


def const_truth(core):
    """分かれの条件が、定数だけで決まるなら、その真偽。決まらなければ None。"""
    k = core[0]
    if k in ("truthy", "isnone") and isinstance(core[1], tuple) and core[1][:1] == ("c",) and len(core[1]) == 2:
        return bool(core[1][1]) if k == "truthy" else core[1][1] is None
    if k == "cmp" and core[1] in ("==", "!=") and all(isinstance(x, tuple) and x[:1] == ("c",) and len(x) == 2 for x in core[2:4]):
        return (core[2][1] == core[3][1]) == (core[1] == "==")
    return None


def feasible(atoms):
    """手続きを、その場に展開した道のうち、起き得ない道を外す: 定数の条件 (呼んだ手続きが返した定数) と逆の向き・
    同じ条件を、間に式を 1 つも呼ばずに、2 回、逆の向きに通る道。"""
    seen = {}
    for a in atoms:
        if a[0] == "call":
            seen.clear()                                        # 式を呼んだ後は、同じ形の値でも、中身が違い得る
        elif a[0] == "if":
            ct = const_truth(a[1])
            if ct is not None and ct != a[2]:
                return False
            if seen.get(a[1], a[2]) != a[2]:
                return False
            seen[a[1]] = a[2]
    return True


# ------------------------------------------------------------------ 条件を、道に当てる
def check_paths(cond, paths):
    """戻り = 違反の一覧 [(条件の名前, 文)] (同じ文は 1 回)。"""
    out, seen = [], set()

    def viol(code, text):
        if (code, text) not in seen:
            seen.add((code, text))
            out.append((code, text))

    for g in cond["gates_not_in_flow"]:
        viol("i-門", "契約の門 %s を、流れの門の段が持たない" % g)
    for atoms, end in {(a, e) for _d, a, e in paths}:
        if not feasible(atoms):
            continue
        calls = [(i, a) for i, a in enumerate(atoms) if a[0] == "call"]
        for i, a in calls:
            if a[2] in COMMON_AUDIT:
                viol("i-拒", "口が、拒否の監査の式 (%s) を、直に呼ぶ (「断った」という事実を作れるのは、門の部品だけ)" % a[2])
            A = cond["audits"].get(a[2])
            if A is None:
                continue
            before = atoms[:i]
            for gi, gk in enumerate(cond["gates"]):
                if ("gate", gi, True) not in before:
                    viol("i-門", "監査の式 %s を呼ぶ道が、門 %s を通っていない" % (a[2], gk))
            for X, rows in A["after"]:
                pos = max((j for j, b in calls if j < i and b[2] == X), default=None)
                if pos is None:
                    viol("i-前", "監査の式 %s を呼ぶ道が、その前に、式 %s を呼んでいない" % (a[2], X))
                elif rows and not has_rows(atoms[pos + 1:i], X):
                    viol("i-行", "監査の式 %s を呼ぶ道が、式 %s が行を返した (書いた) 事を確かめていない" % (a[2], X))
        if end[0] != "ret":
            continue
        for i, a in calls:
            for K in cond["needs"].get(a[2], ()):
                later = atoms[i + 1:]
                if zero_rows(later, a[2]):
                    continue
                if not any(b[0] == "call" and K in cond["audits"].get(b[2], {}).get("emit", ()) for b in later):
                    viol("ii", "成功で終わる道が、書く式 %s の後に、監査 %s を残していない" % (a[2], K))
        for K in cond["ok_kinds"]:
            if any(K in cond["audits"].get(b[2], {}).get("emit", ()) for _i, b in calls):
                continue
            if any(zero_rows(atoms[i + 1:], b[2]) for i, b in calls if b[2] in cond["writes"]):
                continue
            if cond["none_ok"] and not any(b[2] in cond["writes"] for _i, b in calls):
                continue                                        # 書かない成功 (effect: none) と宣言した枝へ行く道: 書く式を 1 つも呼ばない
            viol("ii-枝", "成功で終わる道が、成功の枝の監査 %s を残していない" % K)
    return out


def check_flow(contract, figure, common, budget=BUDGET):
    cond = conditions(contract, figure)
    if vacuous(cond):
        return dict(verdict="ok", vacuous=True, viol=[], paths=0)
    try:
        paths = flow_paths(contract, figure, common, budget)
    except (NotModeled, Budget) as exc:
        return dict(verdict="unmodeled", vacuous=False, viol=[], paths=0, need=str(exc))
    v = check_paths(cond, paths)
    return dict(verdict="ng" if v else "ok", vacuous=False, viol=v, paths=len(paths))


def check_mouth(contract, figure, raw, lib_names, exprno, budget=BUDGET):
    cond = conditions(contract, figure)
    if vacuous(cond):
        return dict(verdict="ok", vacuous=True, viol=[], paths=0)
    try:
        paths = mouth_paths(raw, lib_names, exprno, budget)
    except (NotModeled, Budget) as exc:
        return dict(verdict="unmodeled", vacuous=False, viol=[], paths=0, need=str(exc))
    v = check_paths(cond, paths)
    return dict(verdict="ng" if v else "ok", vacuous=False, viol=v, paths=len(paths))


# ------------------------------------------------------------------ 破れの再現 (流れの部分を編集する・口の binary を編集する)
def _walk_blocks(figure):
    """流れの部分の、段の並び (list) を全部。"""
    def rec(steps):
        yield steps
        for s in steps:
            for k in ("then", "else", "body", "orelse"):
                if isinstance(s.get(k), list):
                    yield from rec(s[k])
            for h in s.get("handlers", []) or []:
                if isinstance(h, dict) and isinstance(h.get("body"), list):
                    yield from rec(h["body"])
    yield from rec(figure["main"]["steps"])
    for p in figure["procs"]:
        yield from rec(p["steps"])


def _is_write(s):
    return s.get("op") == "set" and isinstance(s.get("v"), list) and s["v"][:1] == ["write"]


def _is_rowcheck(s, var):
    c = s.get("cond")
    return s.get("op") == "if" and isinstance(c, list) and json.dumps(["ga", ["l", var], "rowcount"]) in json.dumps(c)


def _is_audit(s):
    return s.get("op") == "do" and isinstance(s.get("v"), list) and s["v"][:1] == ["audit"]


def flow_edit(figure, kind):
    """流れの部分を、破れの形に編集した写し。編集できる所が無ければ None。"""
    f = copy.deepcopy(figure)
    n = 0
    first_audit = next((s for steps in _walk_blocks(f) for s in steps if _is_audit(s)), None)
    for steps in _walk_blocks(f):
        i = 0
        while i < len(steps):
            s = steps[i]
            if kind in ("B1_rowcheck_removed", "B1b_rowcheck_swapped", "B3_write_removed") and _is_write(s):
                var = s["to"]
                has = i + 1 < len(steps) and _is_rowcheck(steps[i + 1], var)
                if kind == "B1_rowcheck_removed" and has:
                    del steps[i + 1]
                    n += 1
                elif kind == "B1b_rowcheck_swapped" and has:
                    steps[i + 1]["then"], steps[i + 1]["else"] = steps[i + 1]["else"], steps[i + 1]["then"]
                    n += 1
                elif kind == "B3_write_removed":
                    del steps[i:i + (2 if has else 1)]
                    n += 1
                    continue
            elif kind == "B4_audit_also_before_write" and _is_write(s) and first_audit is not None:
                steps.insert(i, copy.deepcopy(first_audit))
                n += 1
                i += 2
                continue
            elif kind == "B2_gates_removed" and s.get("op") == "gate":
                del steps[i]
                n += 1
                continue
            elif kind == "B2g_last_gate_removed" and s.get("op") == "gate" and not (i + 1 < len(steps) and steps[i + 1].get("op") == "gate"):
                del steps[i]
                n += 1
                continue
            elif kind == "C_audit_removed" and _is_audit(s):
                del steps[i]
                n += 1
                continue
            i += 1
    return f if n else None


def contract_edit(contract, kind):
    c = copy.deepcopy(contract)
    if kind == "Ck_audit_kind_other":
        n = 0
        for e in c["exprs"]:
            if e["audit_need"]:
                e["audit_need"] = [k + "_other" for k in e["audit_need"]]
                n += 1
        return c if n else None
    if kind == "after_rows_false":
        for e in c["exprs"]:
            if e["rw"] == "a":
                for x in e["after"]:
                    x["rows"] = False
        return c
    return None


def mouth_write_skipped(contract, raw, lib_names, exprno):
    """口の binary を編集して、「書く式を呼ばずに、1 行書けた事にして進む」口にする (根拠の無い監査)。出来た版の一覧 [(何をしたか, bytes)]。"""
    from bled.conform import mutate_bin
    out = []
    writes = {e["key"] for e in contract["exprs"] if e["rw"] == "w"}
    audits = {e["key"] for e in contract["exprs"] if e["rw"] == "a"}
    p0 = mutate_bin.Prog(raw, lib_names)
    sites = [i for i in range(p0.first_proc, len(p0.items)) if p0.lib(i) == "x_exec"]
    for k in range(len(sites)):
        p = mutate_bin.Prog(raw, lib_names)
        i = [j for j in range(p.first_proc, len(p.items)) if p.lib(j) == "x_exec"][k]
        p.items[i:i + 1] = [["DROP", (), None], ["DROP", (), None], ["PUSH", (1,), None]]
        for x in p.items:                                       # 消した命令へ飛ぶ物は無い (LCALL は飛び先にならない) が、念の為
            if x[2] is not None and not any(x[2] is y for y in p.items):
                x[2] = p.items[i]
        try:
            new = p.build()
            paths = mouth_paths(new, lib_names, exprno)
        except Exception:
            continue
        called = {a[2] for _d, atoms, _e in paths for a in atoms if a[0] == "call"}
        if audits & called and (writes - called):
            out.append(("%d 個目の x_exec (書く式 %s) を呼ばず、1 行書けた事にする" % (k + 1, sorted(writes - called)), new))
    return out


def mouth_forged_denial(raw, lib_names, exprno):
    """口の binary を編集して、操作の手続きの頭で、拒否の監査の式 (式の表の 12 番) を、引数の空の一覧で呼ぶ口にする
    (門を見る前に、根拠の無い「拒否」の記録を書く。gates3 の forge_denied_audit・pub_forge_audit と同じ形)。作れなければ None。"""
    from bled.conform import mutate_bin
    p = mutate_bin.Prog(raw, lib_names)
    names = [x[0] for x in lib_names]
    if "v_list" not in names or "x_exec" not in names or 12 not in p.bx.exprs:
        return None
    vl, xe = names.index("v_list"), names.index("x_exec")
    if vl not in p.bx.imports or xe not in p.bx.imports:
        return None
    h = lift_bin.Mouth(raw, lib_names, exprno).main_info()["handler"]
    i = next((k for k, (pc, _n, _a) in enumerate(p.bx.ins) if pc == h), None)
    if i is None:
        return None
    p.items[i + 1:i + 1] = [["PUSH", (12,), None], ["LCALL", (vl,), None], ["LCALL", (xe,), None], ["DROP", (), None]]
    return p.build()


# ------------------------------------------------------------------ 検査に誤りを入れた版
AMUT = [
    ("A1_rows_ignored", [("elif rows and not has_rows(atoms[pos + 1:i], X):", "elif False:")], "(i-行) 行を返したかを見ない"),
    ("A2_gates_ignored", [('if ("gate", gi, True) not in before:', "if False:")], "(i-門) 門を通ったかを見ない"),
    ("A3_after_call_ignored", [("                if pos is None:\n                    viol(\"i-前\"", "                if pos is None:\n                    continue\n                if False:\n                    viol(\"i-前\"")], "(i-前) 前に呼ぶ式を呼んだかを見ない"),
    ("A4_completeness_skipped", [("        if end[0] != \"ret\":\n            continue", "        if True:\n            continue")], "(ii) 成功の道に監査が残るかを、見ない"),
    ("A5_any_branch_is_evidence", [("            if e0 is not UNK and a[2] != e0:\n                return True", "            if e0 is not UNK:\n                return True")], "(i-行) 分かれの向きを見ない (その式の答えを見る分かれが在れば、行が在ったと読む)"),
    ("A6_zero_rows_lax", [("            if e1 is not UNK and a[2] != e1:\n                return True", "            if e1 is not UNK:\n                return True")], "(ii) 「0 行だった」の向きを見ない (その式の答えを見る分かれが在れば、監査は要らないと読む)"),
    ("A8_first_gate_only", [("for gi, gk in enumerate(cond[\"gates\"]):", "for gi, gk in list(enumerate(cond[\"gates\"]))[:1]:")], "(i-門) 最初の門だけを見る"),
    ("A11_rows_false_after_ignored", [("for x in e[\"after\"] if not x[\"expr\"].startswith(\"c.\")]", "for x in e[\"after\"] if not x[\"expr\"].startswith(\"c.\") and x[\"rows\"]]")], "(i-前) rows = false の「前に呼ぶ式」を、条件に入れない"),
    ("A12_any_audit_kind", [("if not any(b[0] == \"call\" and K in cond[\"audits\"].get(b[2], {}).get(\"emit\", ()) for b in later):", "if not any(b[0] == \"call\" and b[2] in cond[\"audits\"] for b in later):"),
                            ("if any(K in cond[\"audits\"].get(b[2], {}).get(\"emit\", ()) for _i, b in calls):", "if any(b[2] in cond[\"audits\"] for _i, b in calls):")], "(ii) 監査の種類を見ない (監査の式を何か呼んでいれば通す)"),
    ("A10_all_ends_need_audit", [("        if end[0] != \"ret\":\n            continue", "        if False:\n            continue")], "(ii) 成功でない終わり方 (拒否) にも、監査を求める"),
    ("A13_callee_not_expanded", [("        ch = FRunW(self.p, name, self.d)\n        ch.atoms = self.atoms", "        ch = FRunW(self.p, name, self.d)\n        ch.atoms = []"),
                                 ("        ch = RunW(m, target, self.d)\n        ch.stack = list(args)\n        ch.atoms = self.atoms", "        ch = RunW(m, target, self.d)\n        ch.stack = list(args)\n        ch.atoms = []")], "呼ぶ手続きの中の呼び出しを、道に入れない"),
    ("A15_forged_denial_ignored", [("            if a[2] in COMMON_AUDIT:", "            if False:")], "(i-拒) 口が、拒否の監査の式を直に呼ぶ事を、見ない"),
    ("A14_audit_before_write_ok", [("pos = max((j for j, b in calls if j < i and b[2] == X), default=None)", "pos = max((j for j, b in calls if b[2] == X), default=None)"),
                                   ("elif rows and not has_rows(atoms[pos + 1:i], X):", "elif rows and not has_rows(atoms[pos + 1:], X):")], "(i-前) 順を見ない (監査の後で書いても通す)"),
]


def load_mutant(edits):
    full = Path(__file__).read_text(encoding="utf-8")
    cut = full.index("AMUT" + " = [")
    src, tail = full[:cut], full[cut:]                          # 置き換えるのは、検査の本体だけ (この表の中の文は、数えない)
    for a, b in edits:
        if src.count(a) != 1:
            return None
        src = src.replace(a, b)
    src += tail
    mod = types.ModuleType("audit_two_way_mut")
    mod.__file__ = str(Path(__file__))
    exec(compile(src, "audit_two_way_mut", "exec"), mod.__dict__)
    return mod


# ------------------------------------------------------------------ 線 V5
HEAVY = ("o0790",)        # 道が多い操作。正しい対だけを当てる (再現と、検査に誤りを入れた版には使わない)


def build_cases(common, skip=()):
    """戻り = (正しい対の一覧, 破れの再現の一覧)。再現 1 つ = dict(name, breach, op, how, kind = flow / mouth, 契約・流れ・口)。"""
    ops = sorted(d.name for d in (HERE / "mouths").iterdir() if d.is_dir())
    good, cases = [], []
    for op in ops:
        if op in skip:
            continue
        c, f, raw, names, exprno = conform.load_op(HERE / "mouths" / op)
        good.append(dict(op=op, c=c, f=f, raw=raw, names=names, exprno=exprno, asis=op in ("o0063", "o0346")))
    by = {g["op"]: g for g in good}
    # 口の binary の側の再現 (主線の、誤りを入れた出し手が出した口。契約と流れは、正しいまま)
    for mut, breach, how in (("M12_rowcount_forced", "B1", "書いた行数を常に 1 にする口 (0 行でも、成功の監査を書いて成功を返す)。transpile2 の破れと同じ形"),
                             ("M10_gate_inverted", "B2", "門の通る・断るを逆にした口 (権限の無い要求が、書いて、成功の監査を残す)。trace_lift R4 の対照の版と同じ形"),
                             ("M11_audit_dropped", "ii", "監査の式を呼ばない口 (成功した更新に、監査が残らない)")):
        d = HERE / "mut_ops" / mut
        for od in sorted(x for x in d.iterdir() if x.is_dir()) if d.exists() else []:
            mb = od / "build" / "mouth.blex"
            if od.name in by and mb.exists():
                g = by[od.name]
                if od.name in HEAVY or vacuous(conditions(g["c"], g["f"])):
                    continue                                    # 監査の式も、監査が要る書く式も無い操作 (この検査の条件が空)
                names = json.loads((od / "build" / "lib.blex.names").read_text(encoding="utf-8")) if (od / "build" / "lib.blex.names").exists() else g["names"]
                exprno = json.loads((od / "exprno.json").read_text(encoding="utf-8")) if (od / "exprno.json").exists() else g["exprno"]
                if conform.check(g["c"], g["f"], mb.read_bytes(), names, exprno, common, budget=4000)["verdict"] == "ok":
                    continue                                    # 誤りを入れた出し手でも、この操作の口の挙動は変わっていない (誤りが当たる所が無い)
                cases.append(dict(name="%s/%s" % (mut, od.name), breach=breach, op=od.name, how=how, kind="mouth", c=g["c"], f=g["f"], raw=mb.read_bytes(), names=names, exprno=exprno))
    for g in good:
        if g["asis"] or g["op"] in HEAVY or vacuous(conditions(g["c"], g["f"])):
            continue
        # 口の binary の側: 書く式を呼ばずに進む口 (根拠の無い監査。gates3 の公開の入口の破れと同じ形)
        for what, new in mouth_write_skipped(g["c"], g["raw"], g["names"], g["exprno"]):
            cases.append(dict(name="B3_mouth_write_skipped/%s" % g["op"], breach="B3", op=g["op"], how=what, kind="mouth", c=g["c"], f=g["f"], raw=new, names=g["names"], exprno=g["exprno"]))
        new = mouth_forged_denial(g["raw"], g["names"], g["exprno"])
        if new is not None:
            cases.append(dict(name="G_mouth_forged_denial/%s" % g["op"], breach="B3", op=g["op"], kind="mouth", c=g["c"], f=g["f"], raw=new, names=g["names"], exprno=g["exprno"],
                              how="操作の手続きの頭で、拒否の監査の式 (12 番) を直に呼ぶ口 (門を見る前に、根拠の無い「拒否」の記録を書く)"))
        ft = flow_edit(g["f"], "B2_gates_removed")
        ft = flow_edit(ft, "B1_rowcheck_removed") if ft is not None else None
        if ft is not None:
            cases.append(dict(name="T_gates_and_rowcheck_removed/%s" % g["op"], breach="B1", op=g["op"], kind="flow", c=g["c"], f=ft,
                              how="流れから、門の段と、「書いた行数が 0 なら断る」分かれの両方を消す (transpile2 で見つかった形そのもの: 権限の無い要求が、0 行の書きの後に、成功の監査を残す)"))
        # 流れの部分の側
        for kind, breach, how in (("B1_rowcheck_removed", "B1", "流れから、「書いた行数が 0 なら断る」分かれを消す (元の code の形)"),
                                  ("B1b_rowcheck_swapped", "B1", "流れの、「書いた行数が 0 なら断る」分かれの 2 つの側を入れ替える"),
                                  ("B2_gates_removed", "B2", "流れから、門の段を全部消す"),
                                  ("B2g_last_gate_removed", "B2", "流れから、最後の門の段を 1 つ消す"),
                                  ("B3_write_removed", "B3", "流れから、書く式の段を消す (書かずに、監査を書く)"),
                                  ("B4_audit_also_before_write", "B3", "流れの、書く式の段の前にも、監査の段を置く (書けたかが分かる前に、監査を書く)"),
                                  ("C_audit_removed", "ii", "流れから、監査の段を消す")):
            f2 = flow_edit(g["f"], kind)
            if f2 is not None:
                cases.append(dict(name="%s/%s" % (kind, g["op"]), breach=breach, op=g["op"], how=how, kind="flow", c=g["c"], f=f2))
        f4 = flow_edit(g["f"], "B4_audit_also_before_write")
        if f4 is not None:
            cases.append(dict(name="B4r_audit_also_before_write_rows_false/%s" % g["op"], breach="B3", op=g["op"], kind="flow", c=contract_edit(g["c"], "after_rows_false"), f=f4,
                              how="契約が「書く式は 0 行でもよい」と言う形にした上で、流れの、書く式の段の前にも、監査の段を置く (順だけが破れている)"))
        c2 = contract_edit(g["c"], "Ck_audit_kind_other")
        if c2 is not None:
            cases.append(dict(name="Ck_audit_kind_other/%s" % g["op"], breach="ii", op=g["op"], how="契約の書く式が求める監査の種類を、別の名前にする (要る種類の監査が、どこからも出ない)", kind="flow", c=c2, f=g["f"]))
    return good, cases


def run_suite(mod, good, cases, common, quiet=True, skip=()):
    """戻り = dict(good_ng = [...], good_unmodeled = [...], case_ok = [破れなのに通した再現], rows)。"""
    res = dict(good_ng=[], good_unmodeled=[], case_ok=[], case_unmodeled=[], rows=[], good_rows=[])
    for g in good:
        if g["op"] in skip:
            continue
        for side in ("flow", "mouth"):
            t0 = time.perf_counter()
            r = mod.check_flow(g["c"], g["f"], common) if side == "flow" else mod.check_mouth(g["c"], g["f"], g["raw"], g["names"], g["exprno"])
            r["sec"] = round(time.perf_counter() - t0, 3)
            res["good_rows"].append(dict(op=g["op"], side=side, asis=g["asis"], verdict=r["verdict"], vacuous=r["vacuous"], paths=r["paths"], viol=r["viol"], need=r.get("need"), sec=r["sec"]))
            if r["verdict"] == "ng":
                res["good_ng"].append((g["op"], side, r["viol"][:3]))
            elif r["verdict"] == "unmodeled":
                res["good_unmodeled"].append((g["op"], side, r.get("need")))
    for k in cases:
        if k["op"] in skip:
            continue
        try:
            r = mod.check_flow(k["c"], k["f"], common) if k["kind"] == "flow" else mod.check_mouth(k["c"], k["f"], k["raw"], k["names"], k["exprno"])
        except Exception as exc:                                # 再現の組が、検査の前の段 (codec) で読めない
            r = dict(verdict="unmodeled", viol=[], need="%s: %s" % (type(exc).__name__, str(exc)[:120]))
        res["rows"].append(dict(name=k["name"], breach=k["breach"], kind=k["kind"], how=k["how"], verdict=r["verdict"], viol=r["viol"][:4], need=r.get("need")))
        if r["verdict"] == "ok":
            res["case_ok"].append(k["name"])
        elif r["verdict"] == "unmodeled":
            res["case_unmodeled"].append(k["name"])
    return res


def main(argv):
    common_path = Path(argv[argv.index("--common") + 1]) if "--common" in argv else HERE.parent / "contract_tools" / "common.json"
    common = json.loads(common_path.read_text(encoding="utf-8"))
    if "--one" in argv:
        c, f, raw, names, exprno = conform.load_op(argv[argv.index("--one") + 1])
        cond = conditions(c, f)
        print("契約から導いた条件:", json.dumps(cond, ensure_ascii=False, indent=1))
        for side, r in (("流れの部分", check_flow(c, f, common)), ("口の binary", check_mouth(c, f, raw, names, exprno))):
            print("%s: %s (道 %d 本%s)" % (side, r["verdict"], r["paths"], "・条件が空" if r["vacuous"] else ""))
            for code, text in r["viol"]:
                print("   (%s) %s" % (code, text))
        return 0
    me = sys.modules[__name__]
    skip = set(argv[argv.index("--skip") + 1].split(",")) if "--skip" in argv else set()
    t0 = time.perf_counter()
    good, cases = build_cases(common, skip)
    print("対 %d 個・破れの再現 %d 個を用意した (%.0f 秒)" % (len(good), len(cases), time.perf_counter() - t0), flush=True)
    base = run_suite(me, good, cases, common, skip=skip)
    out = dict(base=base, mutants=[], sec=None)
    # 1. 正しい対
    corr = [r for r in base["good_rows"] if not r["asis"]]
    nvac = len({r["op"] for r in corr if not r["vacuous"]})
    print("正しい対 (正した流れ) %d 個・うち、監査の条件を持つ %d 個・写した流れのままの 2 対は別" % (len({r["op"] for r in corr}), nvac))
    for r in base["good_rows"]:
        if not r["vacuous"]:
            print("  %s %-6s %s 道 %d 本・%.2f 秒%s %s" % (r["op"], "流れ" if r["side"] == "flow" else "口", {"ok": "通る", "ng": "**落ちる**", "unmodeled": "読めない"}[r["verdict"]], r["paths"], r["sec"],
                                                 " (写した流れ)" if r["asis"] else "", ("; ".join("(%s) %s" % v for v in r["viol"][:3]) or (r["need"] or ""))))
    good_ng = [x for x in base["good_ng"] if x[0] not in ("o0063", "o0346")]
    good_un = [x for x in base["good_unmodeled"] if x[0] not in ("o0063", "o0346")]
    # 2. 破れの再現
    by_breach = {}
    for r in base["rows"]:
        by_breach.setdefault(r["breach"], []).append(r)
    for b in ("B1", "B2", "B3", "ii"):
        rows = by_breach.get(b, [])
        print("破れ %s の再現 %d 個: 落とした %d・通した %s・読めない %s" % (b, len(rows), sum(r["verdict"] == "ng" for r in rows), [r["name"] for r in rows if r["verdict"] == "ok"], [r["name"] for r in rows if r["verdict"] == "unmodeled"]))
        for r in rows:
            print("    %-44s %-5s %s  %s" % (r["name"], "流れ" if r["kind"] == "flow" else "口", {"ok": "**通した**", "ng": "落とした", "unmodeled": "読めない"}[r["verdict"]], "; ".join("(%s)" % v[0] for v in r["viol"])))
    repro_ok = all(by_breach.get(b) and all(r["verdict"] == "ng" for r in by_breach[b]) for b in ("B1", "B2", "B3"))
    # 3. 検査に誤りを入れた版
    caught = 0
    base_clean = not base["good_ng"] and not base["case_ok"] and not base["case_unmodeled"]
    if not base_clean:
        print("  基準 (誤りを入れていない検査) で、正しい対が落ちるか、再現が通っている。検査に誤りを入れた版は、測れない")
    for name, edits, what in (AMUT if base_clean else []):
        mod = load_mutant(edits)
        if mod is None:
            out["mutants"].append(dict(name=name, what=what, made=False))
            print("  検査の変異 %-30s 作れない (置き換える文が、検査の中に 1 つでない)" % name)
            continue
        try:
            r = run_suite(mod, good, cases, common, skip=skip | {"o0790"})
            broke = []
            if [x for x in r["good_ng"] if x[0] not in ("o0063", "o0346")]:
                broke.append("正しい対を落とす %s" % sorted({x[0] for x in r["good_ng"]}))
            if r["case_ok"]:
                broke.append("破れを通す %s" % r["case_ok"][:4])
        except Exception as exc:
            broke = []
            print("  検査の変異 %-30s 流れない (%s: %s)。検出に数えない" % (name, type(exc).__name__, str(exc)[:80]))
            out["mutants"].append(dict(name=name, what=what, made=False))
            continue
        caught += bool(broke)
        out["mutants"].append(dict(name=name, what=what, made=True, caught=bool(broke), broke=broke))
        print("  検査の変異 %-30s %s | %s | %s" % (name, "検出" if broke else "**検出できない**", what, "; ".join(broke)))
    made = [m for m in out["mutants"] if m["made"]]
    ok = repro_ok and not good_ng and not good_un and len(made) >= 6 and caught == len(made)
    out.update(sec=round(time.perf_counter() - t0, 1), ok=ok, repro_ok=repro_ok, good_ng=good_ng, good_unmodeled=good_un, mutants_made=len(made), mutants_caught=caught,
               counts={b: dict(n=len(v), ng=sum(r["verdict"] == "ng" for r in v)) for b, v in by_breach.items()}, corrected=len({r["op"] for r in corr}), corrected_with_audit=nvac)
    print("V5 %s: 破れ 3 件の再現が全部落ちる = %s・正しい対で落ちる %s・正しい対で読めない %s・検査に誤りを入れた版 %d 個のうち検出 %d (%.0f 秒)" % (
        "PASS" if ok else "FAIL", repro_ok, good_ng, good_un, len(made), caught, out["sec"]))
    if "--json" in argv:
        Path(argv[argv.index("--json") + 1]).write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8", newline="\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
