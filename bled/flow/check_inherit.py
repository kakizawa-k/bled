#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_inherit.py — 図 (と契約) に、「引き継いではいけない型」(NO_INHERIT.md) が在るかを、機械で見る (標準の library だけ)。

使い方:
  python -X utf8 check_inherit.py 契約.json 図.json [...]
  python -X utf8 check_inherit.py --dir pairs
終了コード: 1 つも当たらなければ 0・当たれば 1。
型は、操作の名前・経路・表の名前で分けない (図と契約の形だけを見る)。型の一覧と、正し方は NO_INHERIT.md。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from bled.flow import check_figure as CF   # noqa: E402

CALLS = ("rows", "write", "audit", "outbox", "enqueue")
RANGE_KEYS = ("min", "max", "min_len", "max_len", "enum", "pattern")
FAILS = ("fail", "raise", "reraise", "todo")
# 型 → (名前, 正し方: auto = 機械の規則で正す / ask = 人に聞く)
TYPES = {
    "N01a": ("監査の失敗を握り潰して、成功へ進む", "auto"),
    "N01b": ("失敗を握り潰して、先へ進む (何でも受ける catch。続けてよいのは、外の相手の失敗と名指しした時だけ)", "auto"),
    "N02a": ("行を指して書いた結果が 0 行でも、成功の監査を書いて成功で終わる", "auto"),
    "N02b": ("0 行でも正しい書きだけの後に、成功の監査を書く (書いた行数が、監査に無い)", "auto"),
    "N02x": ("同上 (書いた行数を、監査の所まで機械で運べない形)", "ask"),
    "N02c": ("行を指して書いた結果を見ていないが、「無い」時の終わり方が、同じ並びから決まらない", "ask"),
    "N03": ("門を通る前に、成功の監査を書く", "ask"),
    "N04": ("契約が言う入力の欄の範囲を、流れが検査しない", "auto"),
    "N04p": ("契約が言う入力の欄の pattern を、流れが検査できない (図の形に、正規表現の部品が無い)", "ask"),
    "N05": ("書いた道が、監査を呼ばずに成功で終わる", "ask"),
    "N06a": ("門に出ず、流れの中だけに在る権限の確かめ (403 で終わる段。門の種類に当たる形)", "auto"),
    "N06c": ("門に出ず、流れの中だけに在る権限の確かめ (行に依る確かめ・門の種類に当たらない形)", "ask"),
    "N06b": ("宣言だけで、流れの中で何も断らない門", "ask"),
    "N07": ("口が決められる値 (入力の欄) で、権限の確かめの対象が変わる", "ask"),
    "N08a": ("tenant の境が、式の文に無い (行の守りだけに任せている)", "auto"),
    "N08b": ("tenant の境を、口の中で比べている (式の文と行の守りに在るべき物)", "auto"),
    "N08c": ("tenant の境を、口の中で比べている (機械で外せない形)", "ask"),
    "N09a": ("必ず 500 になる段 (失敗を起こす段)", "ask"),
    "N09b": ("行が無い時に、null の欄を読んで 500 になる道", "ask"),
    "N10a": ("届かない段", "auto"),
    "N10b": ("どこからも呼ばれない手続き", "auto"),
    "N10c": ("使われない値 (置いたが、読まない)", "auto"),
    "N10d": ("使われない文言 (文言が空でないのに、「無ければこれ」の側が付いている)", "auto"),
    "N11": ("流れの途中の「確定」の印 (元は、確定してから監査を書く)", "auto"),
    "N12": ("監査の式の、対象の id (target_id) が、行の id でない値 (口の作った値)", "auto"),
    "N12x": ("書く式の、行を指す引数が、口の作った値 (か、監査の対象を、機械で移せない形)", "ask"),
    "N16": ("中身の無い if (条件で式の文を組み替える元の code を、訳す時に落とした疑い。写した図が、元と違う)", "redo"),
    "N13": ("門の中身と、書く式の文の中の権限の条件が食い違う (門だけを変えて、式の文が古い)", "ask"),
    "N15": ("行の持ち主の確かめが、口にしか無い (書く式の文に、券の利用者の条件が無い)", "auto"),
    "N15x": ("行の持ち主の確かめが、口にしか無い (書く式の文を、機械で直せない形)", "ask"),
}


# ───────────────────────── 図を歩く小道具 ─────────────────────────
def walk(steps, path, fn, parents=()):
    """全部の段に fn(並び, 位置, 段, 場所, 親の段の並び) を当てる。"""
    for i, s in enumerate(steps):
        p = "%s[%d]" % (path, i)
        fn(steps, i, s, p, parents)
        for k in ("then", "else", "do"):
            if isinstance(s.get(k), list):
                walk(s[k], "%s.%s" % (p, k), fn, parents + ((s, k),))
        for hi, h in enumerate(s.get("catch", []) if isinstance(s.get("catch"), list) else []):
            walk(h["do"], "%s.catch[%d]" % (p, hi), fn, parents + ((s, "catch"),))


def funcs(fig):
    yield "main", fig["main"]["steps"], "main"
    for p in fig["procs"]:
        yield p["name"], p["steps"], "proc:%s" % p["name"]


def own_exprs(step):
    """その段が直に持つ式 (中の並びの段の式は入れない)。"""
    return [v for k, v in step.items() if k in ("v", "cond", "in", "on", "key", "msg", "det") and isinstance(v, list)]


def subexprs(e, out=None):
    if out is None:
        out = []
    if isinstance(e, list):
        if e and isinstance(e[0], str) and e[0] in EXPR_KINDS:
            out.append(e)
        for x in e:
            subexprs(x, out)
    return out


EXPR_KINDS = {"rows", "write", "audit", "text", "outbox", "enqueue", "c", "l", "ctx", "ga", "gad", "gi", "sl", "bin", "neg", "not", "cmp", "and", "or", "ife", "isinst", "str", "fstr",
              "list", "dict", "builtin", "range", "meth", "callfn", "first", "one", "col0", "lc", "opt", "commit", "role"}


def block_exprs(steps):
    out = []
    walk(steps, "", lambda _l, _i, s, _p, _pa: [subexprs(x, out) for x in own_exprs(s)])
    return out


def all_paths_fail(steps):
    """その並びの、どの道も、失敗 (fail・raise・reraise・todo) で終わるか。"""
    if not steps:
        return False
    last = steps[-1]
    if last.get("op") in FAILS:
        return True
    if last.get("op") == "if":
        return all_paths_fail(last["then"]) and all_paths_fail(last["else"])
    return False


def ends(steps):
    """その並びの、どの道も、先へ進まないか (失敗・return・end・break・continue)。"""
    if not steps:
        return False
    last = steps[-1]
    if last.get("op") in FAILS + ("return", "end", "break", "continue"):
        return True
    if last.get("op") == "if":
        return ends(last["then"]) and ends(last["else"])
    return False


def is_tenant_side(e):
    return (e[0] == "ga" and e[2] == "tenant_id") or (e[0] == "l" and e[1] == "tenant_id")


def gate_shape(cond):
    """流れの中の権限の確かめの条件が、門の種類に当たる形か。当たれば (門の種類, 値)。
    見る形は 2 つ (権限の共通の部品の名前で引く): 管理者の階層 < n・Lv < n。値は、券の持ち主から来ている事 (式の形で見る)。"""
    if cond[0] == "cmp" and cond[1] == "<" and cond[3][0] == "c" and isinstance(cond[3][1], int) and not isinstance(cond[3][1], bool):
        a = cond[2]
        if a[0] == "callfn" and a[1].endswith("admin_tier_rank") and len(a[2]) == 1 and a[2][0][0] == "ga" and a[2][0][2] == "roles":
            return ("admin_tier", cond[3][1])
        if a[0] == "ga" and a[2] == "clearance_lv":
            return ("lv", cond[3][1])
    return None


def rows_carry_plan(fig, fname, lst, i, step):
    """行を指さない書く式の「書いた行数」を、監査の所まで運ぶ手 (機械で決まる形だけ)。無ければ None。
    A: 書く段と、監査の段が、同じ並びの持ち主 (本体か、同じ手続き) に在る
    B: 書く段が手続きの一番上の並びに在り、その手続きの return が 1 つだけで、書く段より後ろ。その手続きを呼ぶ所が 1 つだけで、`set x = callfn …` の形。その並びの持ち主に監査の段が在る"""
    owner = next(st for n, st, _p in funcs(fig) if n == fname)
    if any(e[0] == "audit" for e in block_exprs(owner)):
        return ("A",)
    if fname == "main" or lst is not owner:
        return None
    rets = []
    walk(owner, "", lambda l_, i_, s_, p_, pa_: rets.append((l_, i_)) if s_.get("op") == "return" else None)
    if len(rets) != 1 or rets[0][0] is not owner or rets[0][1] < i:
        return None
    calls_ = []
    for n, st, _p in funcs(fig):
        def each(l_, i_, s_, p_, pa_, n=n, st=st):
            for top in own_exprs(s_):
                for e in subexprs(top):
                    if e[0] == "callfn" and e[1] == fname:
                        calls_.append((n, st, l_, i_, s_, s_.get("op") == "set" and s_["v"] is e))
        walk(st, "", each)
    if len(calls_) != 1 or not calls_[0][5]:
        return None
    n, st, l_, i_, s_, _ok = calls_[0]
    if not any(e[0] == "audit" for e in block_exprs(st)):
        return None
    return ("B", rets[0][1], n, l_, s_)


def is_user_side(e):
    return (e[0] == "ga" and e[2] == "user_id") or (e[0] == "l" and e[1] == "user_id")


def is_user_cmp(e):
    """行の user_id と、券の利用者 (か、それを受けた値) を比べる式。"""
    return e[0] == "cmp" and e[1] in ("==", "!=") and is_user_side(e[2]) and is_user_side(e[3]) and e[2] != e[3] and e[2][0] == "ga" and e[2][1][0] == "l"


def gate_text_in_sql(g, sql):
    """門 1 つの条件が、式の文に在るか (文の形は、権限の事実の式・書く式の where と同じ書き方を見る)。"""
    if g["kind"] == "admin_tier":
        return "bled.admin_rank(a.roles) >= %d" % g["min"] in sql
    if g["kind"] == "lv":
        return "a.clearance_lv >= %d" % g["min"] in sql
    if g["kind"] in ("panel", "role"):
        return "ARRAY[" + ",".join("'%s'" % r for r in sorted(g["roles"])) + "]" in sql
    return True


def is_tenant_cmp(e):
    return e[0] == "cmp" and e[1] in ("==", "!=") and is_tenant_side(e[2]) and is_tenant_side(e[3]) and (e[2][0] == "ga" or e[3][0] == "ga") and e[2] != e[3]


def null_test(e):
    """「x が null か」を調べる式なら x。"""
    if e[0] == "cmp" and e[1] == "is" and e[3] == ["c", None] and e[2][0] == "l":
        return e[2][1]
    if e[0] == "not" and e[1][0] == "l":
        return e[1][1]
    return None


def nonnull_test(e):
    if e[0] == "cmp" and e[1] == "isnot" and e[3] == ["c", None] and e[2][0] == "l":
        return e[2][1]
    if e[0] == "l":
        return e[1]
    return None


def range_covered(cond_exprs, body_local, fname, key, val):
    """本文の欄 fname の、範囲の 1 つ (key = min・max・min_len・max_len・enum) を調べる比べが、式の中に在るか。"""
    target = ["ga", ["l", body_local], fname]
    for e in cond_exprs:
        if e[0] != "cmp":
            continue
        a, b = e[2], e[3]
        if key in ("min", "max") and a == target and e[1] == ("<" if key == "min" else ">") and b[0] == "c" and b[1] == val:
            return True
        if key in ("min_len", "max_len") and a == ["builtin", "len", [target]] and e[1] == ("<" if key == "min_len" else ">") and b[0] == "c" and b[1] == val:
            return True
        if key == "enum" and a == target and e[1] == "notin" and b[0] == "list" and [x[1] for x in b[1]] == list(val):
            return True
    return False


# ───────────────────────── 型の検査 ─────────────────────────
def scan(contract, figure, common, sql_override=None):
    """戻り = 当たった所の一覧 [{type, at, detail, fix}]。sql_override = 式の key → 文 (写した時の、道具の文で数える時)。"""
    hits = []
    liftable = set()
    has_egress = bool(contract.get("egress")) or "/egress" in contract.get("unknown", [])

    def hit(t, at, detail):
        hits.append({"type": t, "name": TYPES[t][0], "fix": TYPES[t][1], "at": at, "detail": detail})

    exprs = {e["key"]: e for e in contract["exprs"]}
    branches = {b["key"]: b for b in contract["branches"]}
    fields = {"%s.%s" % (x["in"], x["name"]): x for x in contract["input"]["fields"]}
    has_todo = any(1 for _n, st, _p in funcs(figure) for e_ in [0] if any_step(st, lambda s: s.get("op") == "todo"))
    all_exprs = [x for _n, st, _p in funcs(figure) for x in block_exprs(st)]
    audit_called = any(e[0] == "audit" for e in all_exprs)

    def row_targeted(key):
        ex = exprs.get(key)
        return bool(ex) and any(a["use"] == "key" and "col" in a["src"] for a in ex["args"])

    any_row_write = any(e[0] == "write" and row_targeted(e[1]) for e in all_exprs)

    for fname, steps, fpath in funcs(figure):
        fexprs = block_exprs(steps)
        rowcount_locals = {e[1][1] for e in fexprs if e[0] == "ga" and e[2] == "rowcount" and e[1][0] == "l"}
        read_locals = {e[1] for e in fexprs if e[0] == "l"}
        nullable = set()

        def each(lst, i, s, p, parents):
            op = s.get("op")
            # N01 握り潰し
            if op == "try":
                body = block_exprs(s["do"])
                has_audit = any(e[0] == "audit" for e in body)
                for hi, h in enumerate(s["catch"]):
                    if all_paths_fail(h["do"]):
                        continue
                    if has_audit and not any(block_exprs_calls(x["do"]) for x in s["catch"]):
                        hit("N01a", p, "try の中に監査の式。catch %s が、失敗を受けて先へ進む" % h["types"])
                    elif has_audit:
                        hit("N01b", p, "try の中に監査の式。catch %s が、式や手続きを呼んでから先へ進む" % h["types"])
                    elif "egress" in h["types"] and not has_egress:
                        hit("N01b", p, "catch が「外の相手の失敗」を名指ししているが、契約に、外へ出る宛先が無い")
                    elif "any" in h["types"] or "other" in h["types"]:
                        hit("N01b", p, "catch %s が、失敗を受けて先へ進む (try の中: %s)" % (h["types"], sorted({e[0] + ":" + e[1] for e in body if e[0] in CALLS + ("callfn",)}) or "式も手続きも呼ばない計算"))
            # N02 書いた結果を見ない
            for top in own_exprs(s):
                for e in subexprs(top):
                    if e[0] != "write":
                        continue
                    checked = any(x[0] == "ga" and x[2] == "rowcount" and x[1] is e for x in subexprs(top)) or (op == "set" and s["v"] is e and s["to"] in rowcount_locals)
                    if checked or not audit_called:
                        continue
                    if row_targeted(e[1]):
                        nf = null_exit_arm(figure, steps, e, exprs[e[1]]) if (op == "do" and s["v"] is e) else None
                        hit("N02a" if nf else "N02c", p, "書く式 %s の結果 (書いた行数) を見ずに進み、後で成功の監査を書く" % e[1])
                    elif not any_row_write:
                        plan = rows_carry_plan(figure, fname, lst, i, s) if (op == "do" and s["v"] is e) else None
                        hit("N02b" if plan else "N02x", p, "書く式 %s は、行を指さない (0 行でも正しい)。この後に成功の監査を書くが、書いた行数が監査に無い" % e[1])
            # N06a 流れの中の権限の確かめ・N07
            if op == "fail" and "branch" in s:
                b = branches.get(s["branch"])
                if b is not None and b.get("status") == 403:
                    lift = gate_shape(parents[-1][0]["cond"]) if (parents and parents[-1][0].get("op") == "if" and parents[-1][1] == "then" and len(parents[-1][0]["then"]) == 1) else None
                    if lift:
                        liftable.add(p)
                        hit("N06a", p, "403 (%s) で終わる段が、門でなく、流れの中に在る。条件は、門の種類 %s (%s 以上) に当たる" % (b.get("code"), lift[0], lift[1]))
                    else:
                        hit("N06c", p, "403 (%s) で終わる段が、門でなく、流れの中に在る (門の種類に当たらない条件)" % b.get("code"))
            # N08b 口の中の tenant の比べ
            for top in own_exprs(s):
                for e in subexprs(top):
                    if is_tenant_cmp(e):
                        ok_shape = op == "if" and e[1] == "!=" and (s["cond"] is e or (s["cond"][0] == "or" and any(x is e for x in s["cond"][1]))) and ends(s["then"])
                        hit("N08b" if ok_shape else "N08c", p, "行の tenant_id と、券の tenant を、口の中で比べている")
            # N16 中身の無い if
            if op == "if" and not s["then"] and not s["else"]:
                hit("N16", p, "条件 %s だけが残り、どちらの側にも段が無い (元の code が、この条件で問い合わせを組み替えていた疑い)" % json.dumps(s["cond"], ensure_ascii=False)[:80])
            # N09a
            if op == "raise":
                hit("N09a", p, "失敗を起こす段 (%s)。捕まらなければ 500" % s.get("type"))
            # N10c 使われない値・何もしない段
            if op == "do" and not any(e[0] in CALLS + ("callfn", "meth", "commit") for e in subexprs(s["v"])):
                hit("N10c", p, "何もしない段 (式も手続きも呼ばず、値を捨てる)")
            if op == "set" and s["to"] not in read_locals and not any(e[0] in CALLS + ("callfn",) for e in subexprs(s["v"])) and not s["to"].startswith("__"):
                hit("N10c", p, "値 %s を置くが、この並びの中で読まない" % s["to"])
            # N10d 使われない文言
            if op == "fail" and "branch" in s and s["msg"][0] == "or" and len(s["msg"][1]) == 2 and s["msg"][1][0][0] == "text" and s["msg"][1][1][0] == "c":
                b = branches.get(s["branch"])
                t = (b or {}).get("text")
                td = (common["texts"].get(t[2:]) if t and t.startswith("c.") else contract["texts"].get(t)) if t else None
                if td is not None and td["s"] != "":
                    hit("N10d", p, "文言 %s は空でないのに、「無ければ %r」の側が付いている" % (t, s["msg"][1][1][1]))
            # N11 確定の印
            if op == "commit" or any(e == ["commit"] for top in own_exprs(s) for e in subexprs(top)):
                hit("N11", p, "流れの途中に「確定」の印")

        walk(steps, fpath, each)
        # N09b null の欄を読む
        for at, name in null_derefs(steps, fpath, figure):
            hit("N09b", at, "値 %s は null かもしれない (読む式の最初の行) のに、確かめずに欄を読む" % name)

    main = figure["main"]["steps"]
    # N03 門の前の監査
    gi = [i for i, s in enumerate(main) if s.get("op") == "gate"]
    for i, s in enumerate(main):
        if gi and i < gi[-1] and any(e[0] == "audit" for top in own_exprs(s) for e in subexprs(top)):
            hit("N03", "main[%d]" % i, "門の段より前で、監査の式を呼ぶ")
    # N04 入力の範囲
    for i, s in enumerate(main):
        if s.get("op") == "body" and s["fields"] is not None:
            conds = [e for x in main[i + 1:] if x.get("op") == "if" for e in subexprs(x["cond"])]
            for f in s["fields"]:
                fld = fields.get("body." + f, {})
                for k in RANGE_KEYS:
                    if k not in fld:
                        continue
                    if k == "pattern":
                        hit("N04p", "main[%d]" % i, "本文の欄 %s の pattern %r" % (f, fld[k]))
                    elif not range_covered(conds, s["to"], f, k, fld[k]):
                        hit("N04", "main[%d]" % i, "本文の欄 %s の %s = %r を、流れが検査しない" % (f, k, fld[k]))
        if s.get("op") == "in" and "pattern" in fields.get(s["field"], {}):
            hit("N04p", "main[%d]" % i, "入力の欄 %s の pattern %r" % (s["field"], fields[s["field"]]["pattern"]))
    # N05 監査なしの書き (図の検査の F35 と、監査の式が契約に無い書く操作)
    wkeys = {e[1] for e in all_exprs if e[0] == "write"}
    if wkeys and not any(x["rw"] == "a" for x in contract["exprs"]) and any(exprs.get(k, {}).get("writes") for k in wkeys):
        hit("N05", "/exprs", "書く式 %s を呼ぶのに、監査の式が契約に無い" % sorted(wkeys))
    try:
        E, _i, _a = CF.check_pair(contract, figure, common)
    except Exception:
        E = []
    for code, where, msg in E:
        if code == "F38" and not any(x in msg or where == x for x in liftable):
            hit("N07", where, msg)
        if code == "F35":
            hit("N05", where, msg)
        if code == "F10":
            hit("N10a", where, msg)
        if code in ("F33",):
            hit("N06b", where, msg)
    # N06b 宣言だけの門
    gs = {s["gate"] for s in main if s.get("op") == "gate"}
    for g in contract["gates"]:
        if g["kind"] in CF.AUTHZ_GATES and g["key"] not in gs:
            hit("N06b", "/gates/%s" % g["key"], "契約の門 %s (%s) の段が、図に無い" % (g["key"], g["kind"]))
    # N08a tenant の境が式の文に無い
    for e in contract["exprs"]:
        tables = [t for t in e["reads"] + e["writes"] if t != common["tables"]["audit"] and t not in common["tables"]["unaudited"]]
        sql = (sql_override or {}).get(e["key"], " ".join(e["sql"]))
        if tables and e["sql"] and "bled.tenant()" not in sql:
            hit("N08a", "/exprs/%s" % e["key"], "式 %s は %s を読み書きするが、文に tenant の条件 (bled.tenant()) が無い" % (e["key"], tables))
    # N10b 呼ばれない手続き (未訳の段が残る図では、呼ぶ所が未訳なだけかもしれないので、数えない)
    if not has_todo:
        used, grew = set(), True
        roots = [e[1] for e in block_exprs(main) if e[0] == "callfn"] + [s["proc"] for s in main if s.get("op") == "norm"]
        used.update(roots)
        procs = {p["name"]: p for p in figure["procs"]}
        while grew:
            grew = False
            for n in list(used):
                for e in block_exprs(procs[n]["steps"]) if n in procs else []:
                    if e[0] == "callfn" and e[1] not in used:
                        used.add(e[1])
                        grew = True
        for p in figure["procs"]:
            if p["name"] not in used:
                hit("N10b", "proc:%s" % p["name"], "どこからも呼ばれない手続き")
    # N13 門と、書く式の文
    authz = [g for g in contract["gates"] if g["kind"] in CF.AUTHZ_GATES]
    for e in contract["exprs"]:
        sql = " ".join(e["sql"])
        if e["rw"] == "w" and e["sql"] and "bled.actor()" in sql:
            for g in authz:
                if not gate_text_in_sql(g, sql):
                    hit("N13", "/exprs/%s" % e["key"], "書く式 %s の文に、門 %s (%s) の今の条件が無い" % (e["key"], g["key"], g["kind"]))
    # N15 行の持ち主の確かめが、口にしか無い
    if any(is_user_cmp(e) for e in all_exprs):
        owned = {t for e in contract["exprs"] if e["rw"] == "r" and "user_id" in e["cols"] for t in e["reads"]}
        for e in contract["exprs"]:
            sql = " ".join(e["sql"])
            if e["rw"] == "w" and e["sql"] and set(e["writes"]) & owned and "bled.ticket_user()" not in sql:
                ok = '(m."tenant_id" = bled.tenant()) AND ' in sql
                hit("N15" if ok else "N15x", "/exprs/%s" % e["key"], "口は、読んだ行の user_id を券の利用者と比べているが、同じ表 %s を書く式 %s の文に、その条件が無い" % (sorted(set(e["writes"]) & owned), e["key"]))
    # N12 行を指す引数が、口の作った値
    for e in contract["exprs"]:
        for a in e["args"]:
            if e["rw"] in ("w", "a") and a["use"] == "key" and "mouth" in a["src"]:
                movable = e["rw"] == "a" and a["name"] == "target_id" and all(x[2][3] == ["c", None] or x[2][3][0] == "dict" for x in all_exprs if x[0] == "audit" and x[1] == e["key"])
                hit("N12" if movable else "N12x", "/exprs/%s/args/%s" % (e["key"], a["name"]), "式 %s (%s) の、行を指す引数 %s の出どころが、入力・券・式の結果・定数のどれでもない" % (e["key"], e["rw"], a["name"]))
    return hits


def any_step(steps, pred):
    found = []
    walk(steps, "", lambda _l, _i, s, _p, _pa: found.append(1) if pred(s) else None)
    return bool(found)


def block_exprs_calls(steps):
    return [e for e in block_exprs(steps) if e[0] in CALLS + ("callfn",)]


def null_exit_arm(fig, steps, wcall, wexpr):
    """行を指す書く式の呼び出し: その行が「無い」時に、同じ流れがどう終わるか (段の並び) を探す。無ければ None。
    1) 書く式に渡した行の値 x (引数が x.列 の形) を、同じ並びの中で「null なら終わる」と調べている if の、終わる側
    2) x が手続きの戻り値で、その手続きが「読んだ行が null なら fail」で終わる時、その fail (定数と文言だけで出来ている時)"""
    idx = next((i for i, a in enumerate(wexpr["args"]) if a["use"] == "key" and "col" in a["src"]), None)
    if idx is None or idx >= len(wcall[2]):
        return None
    arg = wcall[2][idx]
    if not (arg[0] == "ga" and arg[1][0] == "l"):
        return None
    name = arg[1][1]
    found = []
    src_proc = []

    def each(lst, i, s, p, _pa):
        if s.get("op") == "if" and ends(s["then"]):
            c = s["cond"]
            if any(null_test(t) == name for t in (c[1] if c[0] == "or" else [c])):
                found.append(s["then"])
        if s.get("op") == "set" and s["to"] == name and s["v"][0] == "callfn":
            src_proc.append(s["v"][1])

    walk(steps, "", each)
    if found:
        return found[0]
    for pn in src_proc:
        proc = next((p for p in fig["procs"] if p["name"] == pn), None)
        if proc is None:
            continue
        got = []

        def each2(lst, i, s, p, _pa):
            if s.get("op") == "if" and len(s["then"]) == 1 and s["then"][-1].get("op") == "fail":
                c = s["cond"]
                if any(null_test(t) for t in (c[1] if c[0] == "or" else [c])):
                    fl = s["then"][-1]
                    if not any(e[0] in ("l", "callfn") + CALLS for e in subexprs(fl["msg"]) + subexprs(fl["det"])):
                        got.append(s["then"])

        walk(proc["steps"], "", each2)
        if len(got) == 1:
            return got[0]
    return None


def null_derefs(steps, path, figure):
    """読む式の最初の行 (first) を受けた値の欄を、null でないと確かめずに読む所。軽い流れの追い方 (条件の形だけを見る)。"""
    out = []
    procs = {p["name"]: p for p in figure["procs"]}

    def may_return_null_row(name):
        p = procs.get(name)
        if not p:
            return False
        rets = []
        walk(p["steps"], "", lambda _l, _i, s, _p, _pa: rets.append(s.get("v", ["c", None])) if s.get("op") == "return" else None)
        return any(r == ["c", None] for r in rets) and any(r != ["c", None] and r[0] not in ("c", "dict", "list") for r in rets)

    def expr(e, nn, nullable, at):
        k = e[0]
        if k in ("ga", "gi") and e[1][0] == "l" and e[1][1] in nullable and e[1][1] not in nn:
            out.append((at, e[1][1]))
        if k in ("or", "and"):
            cur = set(nn)
            for x in e[1]:
                expr(x, cur, nullable, at)
                t = null_test(x) if k == "or" else nonnull_test(x)
                if t:
                    cur = cur | {t}
            return
        if k == "ife":
            expr(e[1], nn, nullable, at)
            t1, t0 = nonnull_test(e[1]), null_test(e[1])
            expr(e[2], nn | ({t1} if t1 else set()), nullable, at)
            expr(e[3], nn | ({t0} if t0 else set()), nullable, at)
            return
        for x in e[1:]:
            if isinstance(x, list):
                if x and isinstance(x[0], str) and x[0] in EXPR_KINDS:
                    expr(x, nn, nullable, at)
                else:
                    for y in x:
                        if isinstance(y, list) and y and isinstance(y[0], str) and y[0] in EXPR_KINDS:
                            expr(y, nn, nullable, at)
                        elif isinstance(y, list):
                            for z in y:
                                if isinstance(z, list) and z and isinstance(z[0], str) and z[0] in EXPR_KINDS:
                                    expr(z, nn, nullable, at)

    def block(steps, p, nn, nullable):
        nn, nullable = set(nn), set(nullable)
        for i, s in enumerate(steps):
            at = "%s[%d]" % (p, i)
            op = s.get("op")
            for top in own_exprs(s):
                if op == "if" and top is s["cond"]:
                    continue
                expr(top, nn, nullable, at)
            if op == "set":
                v = s["v"]
                nn.discard(s["to"])
                nullable.discard(s["to"])
                if v[0] == "first" or (v[0] == "callfn" and may_return_null_row(v[1])):
                    nullable.add(s["to"])
            elif op == "if":
                c = s["cond"]
                expr(c, nn, nullable, at)
                terms_or = c[1] if c[0] == "or" else [c]
                terms_and = c[1] if c[0] == "and" else [c]
                null_names = {null_test(t) for t in terms_or} - {None}
                nonnull_names = {nonnull_test(t) for t in terms_and} - {None}
                block(s["then"], at + ".then", nn | nonnull_names, nullable)
                block(s["else"], at + ".else", nn | null_names, nullable)
                if ends(s["then"]):
                    nn |= null_names
                if ends(s["else"]):
                    nn |= nonnull_names
            elif op in ("for", "while"):
                block(s["do"], at + ".do", nn, nullable)
            elif op == "try":
                block(s["do"], at + ".do", nn, nullable)
                for hi, h in enumerate(s["catch"]):
                    block(h["do"], "%s.catch[%d]" % (at, hi), nn, nullable)
                block(s["else"], at + ".else", nn, nullable)
            if op == "todo":
                return

    block(steps, path, set(), set())
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    common = json.loads((HERE.parent / "contract" / "common.json").read_text(encoding="utf-8"))
    pairs = []
    if "--dir" in argv:
        d = Path(argv[argv.index("--dir") + 1])
        for p in sorted(d.glob("*.figure.json")):
            pairs.append((p.with_name(p.name.replace(".figure.json", ".contract.json")), p))
    else:
        pairs = [(Path(args[i]), Path(args[i + 1])) for i in range(0, len(args) - 1, 2)]
    bad = 0
    for cp, fp in pairs:
        c = json.loads(cp.read_text(encoding="utf-8"))
        f = json.loads(fp.read_text(encoding="utf-8"))
        hits = scan(c, f, common)
        if hits:
            bad += 1
            print("NG  %s  (%d か所)" % (fp.name, len(hits)))
            for h in hits:
                print("    %-5s %-4s %s  %s" % (h["type"], h["fix"], h["at"], h["detail"]))
        else:
            print("OK  %s" % fp.name)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
