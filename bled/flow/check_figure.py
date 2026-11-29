#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bled の図 (bled-figure/1) 1 つを検査する (標準の library だけ・LLM を呼ばない)。

使い方:
  python -X utf8 check_figure.py [--common common.json] [--quiet] 契約.json 図.json [契約.json 図.json ...]
  python -X utf8 check_figure.py --dir pairs          (pairs\\<id>.contract.json と <id>.figure.json を全部)
終了コード: 全部通れば 0・1 つでも落ちれば 1。

検査は 3 段:
  J    = figure.schema.json (形)。この file の中の小さな検証器で見る
  F0x  = 図だけの検査 (式の形・届かない段・終わらない道・定義の前に使う値・繰り返しの外の break 等)
  F2x〜 = 契約との突き合わせ (両方向)
道 (path) の数え方は FORM_FIGURE.md の 4 節 (正常の流れ + 明示の raise。段の実行時の失敗から try の handler に入る「暗黙の道」は、
must の計算から外し、I07 として知らせる)。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from bled.contract.check_contract import pattern_ok as _pattern_ok

HERE = Path(__file__).resolve().parent
FORM = "bled-figure/1"

# ───────────────────────── 語彙 (図の形が持つ名前。FORM_FIGURE.md の表と同じ) ─────────────────────────
BUILTINS = {"len": 1, "int": 2, "float": 3, "str": 4, "bool": 5, "list": 6, "dict": 7, "set": 8, "sorted": 9, "min": 10, "max": 11, "sum": 12,
            "any": 13, "all": 14, "enumerate": 15, "zip": 16, "reversed": 17, "abs": 18, "round": 19, "tuple": 20, "repr": 21}
ISINST = {"none": 1, "bool": 2, "int": 3, "float": 4, "str": 5, "list": 6, "dict": 7, "set": 10}
COLTYPES = {"text": 0, "int": 1, "float": 2, "num": 3, "bool": 4, "ts": 5, "date": 6, "json": 9}
EXC = {"any": 0, "app": 1, "KeyError": 2, "IndexError": 3, "TypeError": 4, "ValueError": 5, "ZeroDivisionError": 6, "AttributeError": 7, "other": 8,
       "egress": 10}      # egress = 外の相手 (network の層の先) の失敗。catch でだけ使う
METHODS = {
    "strip": ["str"], "lstrip": ["str"], "rstrip": ["str"], "lower": ["str"], "upper": ["str"], "startswith": ["str"], "endswith": ["str"],
    "split": ["str"], "replace": ["str"], "find": ["str"], "isdigit": ["str"], "capitalize": ["str"], "title": ["str"], "encode": ["str"],
    "casefold": ["str"], "zfill": ["str"], "count": ["str", "list"], "isoformat": ["dt", "str"], "splitlines": ["str"], "partition": ["str"],
    "ljust": ["str"], "rjust": ["str"], "format": ["str"], "rsplit": ["str"], "rfind": ["str"], "removeprefix": ["str"], "removesuffix": ["str"],
    "append": ["list"], "extend": ["list"], "pop": ["list", "dict"], "index": ["list"], "copy": ["list", "dict", "set"], "sort": ["list"],
    "reverse": ["list"], "insert": ["list"], "remove": ["list", "set"], "clear": ["list", "dict", "set"], "get": ["dict"], "keys": ["dict"],
    "values": ["dict"], "items": ["dict"], "update": ["dict", "set"], "setdefault": ["dict"], "add": ["set"], "discard": ["set"],
    "union": ["set"], "intersection": ["set"], "difference": ["set"], "issubset": ["set"], "date": ["dt"],
}
MUTATING = {"append", "extend", "pop", "sort", "reverse", "insert", "remove", "clear", "update", "setdefault", "add", "discard"}
BINOPS = {"+", "-", "*", "/", "//", "%", "**"}
CMPOPS = {"==", "!=", "<", "<=", ">", ">=", "in", "notin", "is", "isnot"}
AUTHZ_GATES = {"panel", "role", "admin_tier", "lv"}
VIA_GATES = {"entitlement", "entitlement_view", "claim"}     # 門の事実を、契約の読む式 (段の via) が運ぶ門 (FORM_FIGURE.md 4.1)
STEP_GATES = AUTHZ_GATES | VIA_GATES                          # 図の gate の段にする門
# 枠 http_tx1 が、図の外で呼ぶ共通の式 (FORM_FIGURE.md 3 節)
FRAME_FIRST = "c.ctx"
FRAME_DENY = "c.audit_perm"         # 門が断る時・状態 403 で終わる時
FRAME_UNAUTH = "c.audit_auth"       # 身元の門が断る時 (may)
STEP_OPS = {"authz", "gate", "in", "body", "check", "norm", "set", "setitem", "do", "if", "for", "while", "break", "continue",
            "return", "end", "fail", "raise", "reraise", "todo", "try", "commit"}
MAIN_TOP_ONLY = {"authz", "gate", "in", "body", "check", "norm"}
INF = 99


def part_ids_of_method(name):
    return ["lib.%s.%s" % (fam, name) for fam in METHODS.get(name, [])]


# ───────────────────────── J: 小さな JSON Schema の検証器 (check_contract.py の validate と同じ部分集合) ─────────────────────────
def _type_ok(v, t):
    return {"object": isinstance(v, dict), "array": isinstance(v, list), "string": isinstance(v, str),
            "integer": isinstance(v, int) and not isinstance(v, bool), "number": isinstance(v, (int, float)) and not isinstance(v, bool),
            "boolean": isinstance(v, bool), "null": v is None}[t]


_RE_CACHE = {}


def _rx(p):
    rx = _RE_CACHE.get(p)
    if rx is None:
        rx = re.compile(p)
        _RE_CACHE[p] = rx
    return rx


def validate(v, sch, root, path="", errs=None):
    if errs is None:
        errs = []
    if "$ref" in sch:
        node = root
        for part in sch["$ref"][2:].split("/"):
            node = node[part]
        validate(v, node, root, path, errs)
        return errs
    if "const" in sch and v != sch["const"]:
        errs.append((path, "値が %r でない" % (sch["const"],)))
    if "enum" in sch and v not in sch["enum"]:
        errs.append((path, "値 %r が、許す値に無い" % (v,)))
    if "type" in sch:
        ts = sch["type"] if isinstance(sch["type"], list) else [sch["type"]]
        if not any(_type_ok(v, t) for t in ts):
            errs.append((path, "型が %s でない" % "|".join(ts)))
            return errs
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if "minimum" in sch and v < sch["minimum"]:
            errs.append((path, "%r は下限 %r より小さい" % (v, sch["minimum"])))
        if "maximum" in sch and v > sch["maximum"]:
            errs.append((path, "%r は上限 %r より大きい" % (v, sch["maximum"])))
    if isinstance(v, str):
        if "pattern" in sch and not _pattern_ok(sch["pattern"], v):       # 両端を留めた形は、文字列の全体に合う事 (契約の検査と同じ関数)
            errs.append((path, "文字列 %r が形 %s に合わない" % (v, sch["pattern"])))
        if "minLength" in sch and len(v) < sch["minLength"]:
            errs.append((path, "短すぎる"))
    if isinstance(v, list):
        if "minItems" in sch and len(v) < sch["minItems"]:
            errs.append((path, "要素が少ない"))
        if "items" in sch:
            for i, x in enumerate(v):
                validate(x, sch["items"], root, "%s/%d" % (path, i), errs)
    if isinstance(v, dict):
        props = sch.get("properties", {})
        for k in sch.get("required", []):
            if k not in v:
                errs.append((path, "欄 %s が無い" % k))
        for k, x in v.items():
            if k in props:
                validate(x, props[k], root, "%s/%s" % (path, k), errs)
            elif sch.get("additionalProperties", True) is False:
                errs.append((path, "知らない欄 %s" % k))
    if "oneOf" in sch:
        hits, sub = 0, []
        for alt in sch["oneOf"]:
            e = validate(v, alt, root, path, [])
            if not e:
                hits += 1
            else:
                sub.append(e)
        if hits != 1:
            best = min(sub, key=len) if sub else []
            errs.append((path, "oneOf のどれか 1 つに合わない (合った数 %d) %s" % (hits, "; ".join("%s %s" % (p or "/", m) for p, m in best[:2]))))
    return errs


# ───────────────────────── 道の上の状態 ─────────────────────────
class St:
    """道の上の状態。要求に 1 つの物 (呼んだ式・通った門・残っている監査) と、手続きごとの物 (定義した値・値の出どころ)。"""
    __slots__ = ("must", "called", "cnt", "gates", "owed", "wrote", "dmust", "dmay", "prov", "dead", "facts", "taint", "tin", "p403", "indec")

    def __init__(self):
        self.must = []          # 必ず呼んだ式 (呼んだ順)
        self.called = set()     # どれかの道で呼んだ式 (must を含む)
        self.cnt = {}           # 1 本の道で呼ぶ回数の最大 (繰り返しの中は INF)
        self.gates = set()      # 必ず通った門
        self.owed = set()       # 書く式を呼んだのに、まだ書いていない監査の種類 (どれかの道で)
        self.wrote = set()      # どれかの道で呼んだ書く式
        self.dmust = set()      # 必ず定義した値
        self.dmay = set()       # どれかの道で定義した値
        self.prov = {}          # 値の出どころ (名前 → tuple)
        self.dead = False       # この先へ進まない (式の途中で、戻らない手続きを呼んだ)
        self.facts = None       # 権限の事実の式を呼んだ後 = 門の key の集合
        self.taint = None       # dead の理由が「未訳の段 (todo)」の時、その枝の名前 (この先は、元の流れの続きとして流す)
        self.tin = set()        # 入力の欄から来た値 (口が決められる値) を持つ名前
        self.p403 = set()       # 通った「流れの中の権限の確かめ」(403 で終わる段) の場所
        self.indec = False      # 入力の値で、成功へ行く道が分かれた後か

    def copy(self):
        s = St()
        s.must, s.called, s.cnt, s.gates, s.owed, s.wrote = list(self.must), set(self.called), dict(self.cnt), set(self.gates), set(self.owed), set(self.wrote)
        s.dmust, s.dmay, s.prov, s.dead, s.facts, s.taint = set(self.dmust), set(self.dmay), dict(self.prov), self.dead, self.facts, self.taint
        s.tin, s.p403, s.indec = set(self.tin), set(self.p403), self.indec
        return s

    def assign(self, o):
        for k in self.__slots__:
            setattr(self, k, getattr(o, k))

    def locals_out(self):
        return (self.dmust, self.dmay, self.prov, self.tin)

    def locals_in(self, t):
        self.dmust, self.dmay, self.prov = t[0], t[1], t[2]
        self.tin = t[3] if len(t) > 3 else set()


MOUTH = ("mouth",)
NONE = ("none",)
NULL_ARG = "\u0001N"          # 口が、null を式の引数に渡す時の文字列 (口と式の間の約束)


def pjoin(a, b):
    """値の出どころの合流。同じならそれ。片方が null で、もう片方が「式の行」なら、行 (null なら、欄を読む所で止まるので)。ほかは「口が作った値」。"""
    if a == b:
        return a
    if a == NONE and b[0] in ("row", "rows"):
        return b
    if b == NONE and a[0] in ("row", "rows"):
        return a
    return MOUTH


def merge(states, soft=()):
    """道の合流。must・門は共通部分、called・owed は和。soft = 暗黙の道だけで届く状態 (must・owed・門には効かせない)。"""
    states = [s for s in states if s is not None and not s.dead]
    soft = [s for s in soft if s is not None and not s.dead]
    if not states:
        if not soft:
            return None
        states, soft = soft, []
    r = states[0].copy()
    for s in states[1:]:
        r.must = [k for k in r.must if k in s.must]
        r.gates &= s.gates
        r.p403 &= s.p403
        r.indec = r.indec or s.indec
        r.owed |= s.owed
        if r.facts != s.facts:
            r.facts = r.facts if s.facts is None else s.facts if r.facts is None else (r.facts & s.facts)
    for s in states[1:] + soft:
        r.called |= s.called
        r.wrote |= s.wrote
        for k, v in s.cnt.items():
            r.cnt[k] = max(r.cnt.get(k, 0), v)
        r.dmust &= s.dmust
        r.dmay |= s.dmay
        r.tin |= s.tin
        for k in list(r.prov):
            r.prov[k] = pjoin(r.prov[k], s.prov.get(k, MOUTH))
    return r


def join(states, soft=()):
    """道の合流。生きている道が 1 本も無く、未訳の段で止まった道が在れば、その状態 (dead・taint つき) を返す。"""
    m = merge(states, soft)
    if m is not None:
        return m
    for x in list(states) + list(soft):
        if x is not None and x.dead and x.taint:
            return x
    return None


def fin(st):
    """段の後: 生きていれば st・未訳の段で止まったなら st (dead・taint つき)・ほかの理由で止まったなら None。"""
    if st is None or not st.dead:
        return st
    return st if st.taint else None


class Raised:
    __slots__ = ("etype", "st", "branch", "path", "op", "implicit")

    def __init__(self, etype, st, branch, path, op, implicit=False):
        self.etype, self.st, self.branch, self.path, self.op, self.implicit = etype, st, branch, path, op, implicit


class Fx:
    """段を流している場所。"""

    def __init__(self, proc=None, raises=None, rets=None, loop=None, top=False, inloop=False, caught=None):
        self.proc, self.raises, self.rets, self.loop, self.top, self.inloop, self.caught = proc, raises if raises is not None else [], rets, loop, top, inloop, caught

    def sub(self, **kw):
        f = Fx(self.proc, self.raises, self.rets, self.loop, False, self.inloop, self.caught)
        f.ctl = getattr(self, "ctl", False)
        for k, v in kw.items():
            setattr(f, k, v)
        return f


class FigErr(Exception):
    def __init__(self, code, path, msg):
        self.code, self.path, self.msg = code, path, msg


# ───────────────────────── 検査の本体 ─────────────────────────
class Analyzer:
    """図を、契約と並べて、道ごとに流す。lenient = 契約が未完成 (対を作る途中) でも落とさず、事実 (occ・sites) だけを集める。"""

    def __init__(self, contract, figure, common, lenient=False):
        self.c, self.f, self.common, self.lenient = contract, figure, common, lenient
        self.E, self.I = [], []
        self.exprs = {e["key"]: e for e in contract.get("exprs", [])}
        self.branches = {b["key"]: b for b in contract.get("branches", [])}
        self.gates = {g["key"]: g for g in contract.get("gates", [])}
        self.fields = {"%s.%s" % (x["in"], x["name"]): x for x in contract.get("input", {}).get("fields", [])}
        self.parts = set(contract.get("parts", []))
        self.procs = {}
        self.stack = []
        self.occ = {}            # 枝 → [終わりの記録]
        self.dead_occ = {}       # 枝 → [未訳の段の後ろ (口は届かない所) での終わりの記録]
        self.dead_called = {}    # 未訳の枝 → その後ろで呼ぶ式
        self.dead = 0            # 今、未訳の段の後ろを流しているか
        self.swept_called = {}   # 未訳の枝 → 途中で止まった段の中に書いて在る式 (流せなかった分を、字面で拾う)
        self.swept_named = set() # 途中で止まった段の中に書いて在る枝の名前
        self.caught_named = set()  # try が捕まえた raise の枝の名前
        self.sites403 = set()      # 流れの中の権限の確かめ (403 で終わる段) の場所
        self.reached = set()       # どれかの道で流した段
        self.f10_cand = set()      # どれかの道で「届かない」と見えた段 (全部の道で届かない時だけ F10)
        self.pending_arms = []     # 条件を畳んで、流さなかった側の並び (最後まで 1 度も流れなければ、条件を知らない物として流す)
        self.sites = []          # 式の呼び出し 1 つずつ
        self.used_parts = set()
        self.used_procs = set()
        self.gate_steps = []
        self.gate_vias = set()   # via の門の段が挙げた、門の事実を運ぶ式
        self.maxcnt = {}
        self.n_steps = 0
        self.n_exprs = 0
        self.kinds = {}
        self.audit_emit = {}     # 監査の種類 → それを書く式
        for e in contract.get("exprs", []):
            for a in e.get("audit_emit", []):
                self.audit_emit.setdefault(a, set()).add(e["key"])
        self.egress = {g["key"]: g for g in contract.get("egress", [])}
        self.enq = {q["job"]: q for q in contract.get("enqueues", [])}

    # ---- 記録 ----
    def err(self, code, path, msg):
        if (code, path, msg) not in self.E:
            self.E.append((code, path, msg))

    def info(self, code, path, msg):
        if (code, path, msg) not in self.I:
            self.I.append((code, path, msg))

    def kind(self, k):
        self.kinds[k] = self.kinds.get(k, 0) + 1

    # ---- 式を呼ぶ ----
    def call(self, key, how, args_prov, st, fx, path, nargs_given=None):
        e = self.exprs.get(key)
        if e is None:
            self.err("F20", path, "図が呼ぶ式 %s が、契約に無い" % key)
        else:
            want = {"rows": "r", "authz": "r", "write": "w", "audit": "a"}[how]
            if e["rw"] != want:
                self.err("F20", path, "式 %s は %s だが、図は %s として呼ぶ" % (key, e["rw"], how))
            n = len(e["args"])
            if nargs_given is not None and nargs_given != n:
                self.err("F21", path, "式 %s の引数は %d 個だが、図は %d 個を渡す" % (key, n, nargs_given))
            if not self.lenient:
                # 門を通る前に、式を呼ばない
                if how != "authz":
                    for gk, g in self.gates.items():
                        if g["kind"] in AUTHZ_GATES and gk not in st.gates:
                            self.err("F32", path, "門 %s を通る前に、式 %s を呼ぶ" % (gk, key))
                        if g["kind"] in VIA_GATES and gk not in st.gates and not (how == "rows" and key in self.gate_vias):
                            self.err("F32", path, "門 %s を通る前に、式 %s を呼ぶ (先に呼べるのは、門の事実を運ぶ読む式 via だけ)" % (gk, key))
                # 先に要る式
                for a in e.get("after", []):
                    if a["expr"] not in st.must:
                        self.err("F24", path, "式 %s は %s の後でしか呼べないが、この道は %s を必ずは呼んでいない" % (key, a["expr"], a["expr"]))
                anyl = e.get("after_any", [])
                if anyl and not any(a["expr"] in st.must for a in anyl):
                    self.err("F24", path, "式 %s の after_any のどれも、この道は必ずは呼んでいない" % key)
                # 引数の出どころ
                for i, a in enumerate(e["args"]):
                    if i >= len(args_prov):
                        break
                    src = a["src"]
                    if "mouth" in src:
                        continue
                    got = args_prov[i]
                    if not src_matches(src, got):
                        self.err("F22", path, "式 %s の引数 %s の出どころ: 契約は %s・図は %s" % (key, a["name"], json.dumps(src, ensure_ascii=False), prov_text(got)))
        self.sites.append(dict(key=key, how=how, path=path, prov=list(args_prov), must=list(st.must), inloop=fx.inloop, proc=fx.proc, dead=self.dead > 0))
        if key not in st.must:
            st.must.append(key)
        st.called.add(key)
        st.cnt[key] = min(INF, st.cnt.get(key, 0) + (INF if fx.inloop else 1))
        if not self.dead or key not in self.maxcnt:
            self.maxcnt[key] = max(self.maxcnt.get(key, 0), st.cnt[key])
        if e is not None:
            if e["rw"] == "w":
                st.wrote.add(key)
                st.owed |= set(e.get("audit_need", []))
            for a in e.get("audit_emit", []):
                st.owed.discard(a)

    # ---- 式 ----
    def ev(self, e, st, fx, path):
        """式を評価の順に流す。戻り = 値の出どころ。st を書き換える。"""
        self.n_exprs += 1
        if not isinstance(e, list) or not e or not isinstance(e[0], str):
            raise FigErr("F02", path, "式の形でない: %s" % json.dumps(e, ensure_ascii=False)[:80])
        k = e[0]
        self.kind("e:" + k)

        def need(n, m=None):
            if not (n <= len(e) - 1 <= (m if m is not None else n)):
                raise FigErr("F02", path, "式 %s の要素の数が合わない" % k)

        def lst(x):
            if not isinstance(x, list):
                raise FigErr("F02", path, "式 %s の中に、一覧が要る" % k)
            return x

        def cond_ev(items):
            """最初の 1 つは必ず・残りは条件つき。"""
            provs = [self.ev(items[0], st, fx, path)]
            if len(items) > 1:
                s2 = st.copy()
                for x in items[1:]:
                    provs.append(self.ev(x, s2, fx, path))
                    if s2.dead:
                        break
                m = merge([st, s2])
                st.assign(m if m is not None else st)
            return provs

        if k == "c":
            need(1)
            v = e[1]
            if isinstance(v, (list, dict)):
                raise FigErr("F02", path, "定数は、文字列・数・真偽・null だけ")
            return const_prov(v)
        if k == "l":
            need(1)
            nm = e[1]
            if not isinstance(nm, str):
                raise FigErr("F02", path, "値の名前が文字列でない")
            if nm not in st.dmay:
                if self.dead:
                    self.info("I12", path, "値 %s は、未訳の段が定義するはずの値 (口は届かない所)" % nm)
                else:
                    self.err("F12", path, "値 %s を、定義の前に使う (どの道でも定義されていない)" % nm)
            elif nm not in st.dmust:
                self.info("I12", path, "値 %s は、定義されない道が在る (その時は null)" % nm)
            return st.prov.get(nm, MOUTH)
        if k == "ctx":
            need(0)
            return ("ctx",)
        if k == "text":
            need(0, 1)
            if not getattr(fx, "in_msg", False):
                raise FigErr("F40", path, "text は、fail の msg の中だけ")
            fx.n_text = getattr(fx, "n_text", 0) + 1
            fx.text_args = len(lst(e[1])) if len(e) > 1 else 0
            for x in (e[1] if len(e) > 1 else []):
                self.ev(x, st, fx, path)
            return MOUTH
        if k in ("ga", "gad"):
            need(2 if k == "ga" else 3)
            b = self.ev(e[1], st, fx, path)
            if not isinstance(e[2], str):
                raise FigErr("F02", path, "欄の名前が文字列でない")
            if k == "gad":
                self.used_parts.add("lib.bi.getattr")
                self.ev(e[3], st, fx, path)
                return MOUTH
            self.check_name(b, e[2], path)
            return attr_prov(b, e[2], self.fields)
        if k == "gi":
            need(2)
            b = self.ev(e[1], st, fx, path)
            self.ev(e[2], st, fx, path)
            if e[2][0] == "c" and isinstance(e[2][1], str):
                self.check_name(b, e[2][1], path)
                return attr_prov(b, e[2][1], self.fields)
            if b[0] == "rows" and e[2] == ["c", 0]:
                return ("row", b[1], frozenset())
            return MOUTH
        if k == "sl":
            need(3)
            for x in e[1:]:
                self.ev(x, st, fx, path)
            return MOUTH
        if k == "bin":
            need(3)
            if e[1] not in BINOPS:
                raise FigErr("F02", path, "知らない演算 %r" % (e[1],))
            self.ev(e[2], st, fx, path)
            self.ev(e[3], st, fx, path)
            return MOUTH
        if k in ("neg", "not", "str", "col0"):
            need(1)
            self.ev(e[1], st, fx, path)
            if k == "str":
                self.used_parts.add("lib.bi.str")
            return MOUTH
        if k in ("first", "one"):
            need(1)
            b = self.ev(e[1], st, fx, path)
            return ("row", b[1], frozenset()) if b[0] == "rows" else MOUTH
        if k == "role":
            # 役の調べ: ["role", "<役の名前>"] = 要求した人の券の役の一覧に、その名前が在るか。相手 (どの値から役を読むか) を書く所が無い形 (券に決まっている)
            need(1)
            if not isinstance(e[1], str) or not e[1]:
                raise FigErr("F02", path, "役の調べ (role) の名前が、文字列でない: %r" % (e[1],))
            return MOUTH
        if k == "cmp":
            need(3)
            if e[1] not in CMPOPS:
                raise FigErr("F02", path, "知らない比べ方 %r" % (e[1],))
            self.ev(e[2], st, fx, path)
            self.ev(e[3], st, fx, path)
            return MOUTH
        if k == "isinst":
            need(2)
            if e[2] not in ISINST:
                raise FigErr("F02", path, "知らない型の名前 %r" % (e[2],))
            self.used_parts.add("lib.bi.isinstance")
            self.ev(e[1], st, fx, path)
            return MOUTH
        if k in ("and", "or"):
            need(1)
            items = lst(e[1])
            if not items:
                raise FigErr("F02", path, "%s の中身が空" % k)
            provs = cond_ev(items)
            out = provs[0]
            for p_ in provs[1:]:
                out = pjoin(out, p_)
            return out
        if k == "ife":
            need(3)
            self.ev(e[1], st, fx, path)
            s1, s2 = st.copy(), st.copy()
            p1 = self.ev(e[2], s1, fx, path)
            p2 = self.ev(e[3], s2, fx, path)
            m = merge([s1, s2])
            if m is None:
                st.dead = True
            else:
                st.assign(m)
            return pjoin(p1, p2)
        if k == "fstr":
            need(1)
            for p in lst(e[1]):
                if isinstance(p, str):
                    continue
                if not (isinstance(p, list) and len(p) == 3 and p[0] == "fmt" and (p[2] is None or isinstance(p[2], str))):
                    raise FigErr("F02", path, "fstr の部品の形でない")
                self.ev(p[1], st, fx, path)
            return MOUTH
        if k == "list":
            need(1)
            for x in lst(e[1]):
                self.ev(x, st, fx, path)
            return MOUTH
        if k == "dict":
            need(1)
            for kv in lst(e[1]):
                if not (isinstance(kv, list) and len(kv) == 2):
                    raise FigErr("F02", path, "dict の中身は [鍵, 値] の並び")
                self.ev(kv[0], st, fx, path)
                self.ev(kv[1], st, fx, path)
            return MOUTH
        if k == "builtin":
            need(2)
            if e[1] not in BUILTINS:
                raise FigErr("F02", path, "知らない組み込み %r" % (e[1],))
            self.used_parts.add("lib.bi." + e[1])
            for x in lst(e[2]):
                self.ev(x, st, fx, path)
            return MOUTH
        if k == "range":
            need(1)
            if len(lst(e[1])) != 3:
                raise FigErr("F02", path, "range は [始め, 終わり, 刻み]")
            self.used_parts.add("lib.bi.range")
            for x in e[1]:
                self.ev(x, st, fx, path)
            return MOUTH
        if k == "meth":
            need(3)
            if e[1] not in METHODS:
                raise FigErr("F02", path, "知らない method %r" % (e[1],))
            self.used_parts.update(part_ids_of_method(e[1]))
            b = self.ev(e[2], st, fx, path)
            for x in lst(e[3]):
                self.ev(x, st, fx, path)
            if e[1] in MUTATING and e[2][0] == "l":
                self.wipe(st, e[2][1])
            return MOUTH
        if k == "opt":
            need(3)
            if not isinstance(e[1], str):
                raise FigErr("F02", path, "opt の名前が文字列でない")
            p = self.ev(e[2], st, fx, path)
            st.dmust.add(e[1]); st.dmay.add(e[1]); st.prov[e[1]] = p
            s2 = st.copy()
            self.ev(e[3], s2, fx, path)
            m = merge([st, s2])
            st.assign(m if m is not None else st)
            return MOUTH
        if k == "lc":
            need(3)
            if e[1] not in ("list", "dict", "set"):
                raise FigErr("F02", path, "lc の種類は list・dict・set")
            self.used_parts.add("lib.bi." + ("set" if e[1] == "set" else e[1])) if e[1] == "set" else None
            gens = lst(e[3])
            if not gens:
                raise FigErr("F02", path, "lc に、回す物が無い")
            for g in gens:
                if not (isinstance(g, list) and len(g) == 3 and isinstance(g[2], list)):
                    raise FigErr("F02", path, "lc の回す物は [受ける名前, 回す式, [条件]]")
            self.ev(gens[0][1], st, fx, path)
            s2 = st.copy()
            fx2 = fx.sub(inloop=True)
            fx2.in_msg = getattr(fx, "in_msg", False)
            for gi_, g in enumerate(gens):
                if gi_ > 0:
                    self.ev(g[1], s2, fx2, path)
                self.define_target(g[0], s2, path)
                for c_ in g[2]:
                    self.ev(c_, s2, fx2, path)
            if e[1] == "dict":
                if not (isinstance(e[2], list) and len(e[2]) == 2 and isinstance(e[2][0], list)):
                    raise FigErr("F02", path, "dict の lc の要素は [鍵, 値]")
                self.ev(e[2][0], s2, fx2, path)
                self.ev(e[2][1], s2, fx2, path)
            else:
                self.ev(e[2], s2, fx2, path)
            # 内包表記の中で受けた名前は、手続きの値として残る (0 回なら定義されない)
            m = merge([st, s2])
            st.assign(m if m is not None else st)
            return MOUTH
        if k == "callfn":
            need(2)
            provs = [self.ev(x, st, fx, path) for x in lst(e[2])]
            return self.call_proc(e[1], provs, e[2], st, fx, path)
        if k in ("rows", "write", "audit", "outbox", "enqueue"):
            if k == "rows":
                need(3)
                key, args, types = e[1], lst(e[2]), lst(e[3])
                for t in types:
                    if t not in COLTYPES:
                        raise FigErr("F02", path, "知らない列の型 %r" % (t,))
                ex_ = self.exprs.get(key)
                if ex_ is not None and len(types) != len(ex_["cols"]):
                    self.err("F23", path, "式 %s の列は %d 個だが、図の列の型は %d 個" % (key, len(ex_["cols"]), len(types)))
                elif ex_ is not None and list(types) != list(ex_.get("col_types") or []):
                    self.err("F23", path, "式 %s の列の型 %s が、契約の col_types %s と違う" % (key, list(types), list(ex_.get("col_types") or [])))
            else:
                need(2)
                key, args = e[1], lst(e[2])
            if k == "outbox":
                g = self.egress.get(key)
                if g is None or g.get("via") != "outbox" or not g.get("expr"):
                    self.err("F37", path, "契約が宣言していない宛先 (出箱) %s を、図が使う" % key)
                    key = "?"
                else:
                    key = g["expr"]
            elif k == "enqueue":
                q = self.enq.get(key)
                if q is None:
                    self.err("F37", path, "契約が宣言していない仕事 %s を、図が積む" % key)
                    key = "?"
                else:
                    key = q["expr"]
            elif k == "write":
                if any(g.get("expr") == key for g in self.egress.values()) or any(q.get("expr") == key for q in self.enq.values()):
                    self.err("F37", path, "出箱・仕事の式 %s は、outbox / enqueue の形で呼ぶ" % key)
            provs = [self.ev(x, st, fx, path) for x in args]
            if st.dead:
                self.swept_called.setdefault(st.taint or "*", set()).add(key)
                return MOUTH
            if k == "audit":
                if len(args) != 4:
                    raise FigErr("F02", path, "audit の引数は [status, target_type, target_id, metadata] の 4 つ")
                ex_ = self.exprs.get(key)
                kinds = (ex_ or {}).get("audit_emit", [])
                ad = self.c.get("audits", {}).get(kinds[0]) if len(kinds) == 1 else None
                if ex_ is not None and ad is None and not self.lenient:
                    self.err("F20", path, "監査の式 %s が書く種類が、契約で 1 つに決まっていない" % key)
                provs = [("const", ad["category"]) if ad else MOUTH, ("const", ad["action"]) if ad else MOUTH] + provs + [MOUTH, MOUTH]
            how = {"rows": "rows", "write": "write", "outbox": "write", "enqueue": "write", "audit": "audit"}[k]
            self.call(key, how, provs, st, fx, path, nargs_given=len(provs))
            # 呼んだ後: 引数に渡した値の名前は、「その式の引数と同じ」と分かる
            ex_ = self.exprs.get(key)
            if ex_ is not None:
                base = 2 if k == "audit" else 0
                for i, a in enumerate(args):
                    j = i + base
                    if a[0] == "l" and st.prov.get(a[1], MOUTH) == MOUTH and j < len(ex_["args"]):
                        st.prov[a[1]] = ("arg", key, ex_["args"][j]["name"])
            if k == "rows":
                return ("rows", key)
            return ("wres", key) if k == "write" else MOUTH       # 書く式の結果 = {rowcount} (出し手が固定で作る)
        if k == "commit":
            need(0)
            return MOUTH
        raise FigErr("F02", path, "知らない式の種類 %r" % (k,))

    def tainted(self, e, st):
        """式の値が、入力の欄から来た値 (口が決められる値) に依るか。DB の式の結果 (rows・write) は、引数が何でも「DB の行」。"""
        if not isinstance(e, list) or not e:
            return False
        if isinstance(e[0], str):
            k = e[0]
            if k == "l":
                return len(e) > 1 and e[1] in st.tin
            if k in ("rows", "write", "audit", "outbox", "enqueue", "c", "ctx", "text"):
                return False
            if k == "callfn" and len(e) > 2:
                proc = self.procs.get(e[1])
                if proc is not None and proc.get("_reads"):
                    return False
            return any(self.tainted(x, st) for x in e[1:])
        return any(self.tainted(x, st) for x in e)

    def wipe(self, st, name):
        """値の中身を書き換えた: その値 (と、同じ行を指す値) の出どころを忘れる。"""
        p = st.prov.get(name)
        for k, v in list(st.prov.items()):
            if k == name or (p is not None and v == p and p[0] in ("row", "rows", "body")):
                st.prov[k] = MOUTH

    def define_target(self, t, st, path):
        if isinstance(t, str):
            st.dmust.add(t); st.dmay.add(t); st.prov[t] = MOUTH
        elif isinstance(t, list) and t:
            for x in t:
                self.define_target(x, st, path)
        else:
            raise FigErr("F02", path, "受ける名前の形でない")

    def call_proc(self, name, provs, arg_exprs, st, fx, path, split=False):
        proc = self.procs.get(name)
        if proc is None:
            self.err("F43", path, "図に無い手続き %s を呼ぶ" % (name,))
            return MOUTH
        self.used_procs.add(name)
        if len(provs) != len(proc["params"]):
            self.err("F43", path, "手続き %s の引数は %d 個だが、%d 個を渡す" % (name, len(proc["params"]), len(provs)))
            return MOUTH
        if name in self.stack:
            self.err("F43", path, "手続き %s が、自分を呼ぶ (再帰)" % name)
            return MOUTH
        if st.dead:
            return MOUTH
        saved = st.locals_out()
        tin_params = {p for p, a in zip(proc["params"], arg_exprs) if self.tainted(a, st)}
        st.dmust, st.dmay, st.prov = set(proc["params"]), set(proc["params"]), {p: v for p, v in zip(proc["params"], provs)}
        st.tin = tin_params
        rets = []
        fx2 = Fx(proc=name, raises=fx.raises, rets=rets, loop=None, top=False, inloop=fx.inloop, caught=None)
        fx2.ctl = getattr(fx, "ctl", False)
        self.stack.append(name)
        work = st.copy()
        n_r0 = len(fx.raises)
        out = self.block(proc["steps"], work, fx2, "proc:%s" % name)
        self.stack.pop()
        # 未訳の道が在る手続き: 元の流れでは、ほかの値も返し得る。戻り値を「定数」と決めつけない
        unsure = any(r.etype == 9 for r in fx.raises[n_r0:]) or (out is not None and out.dead and bool(out.taint))
        mutates = proc.get("_mutates")
        outs = [s for s, _p in rets] + ([out] if out is not None else [])
        live_out = out is not None and not out.dead
        m = merge(outs)
        if m is None:
            st.dead = True
            st.taint = next((x.taint for x in outs if x is not None and x.dead and x.taint), None)
            st.locals_in(saved)
            return MOUTH
        if split and not unsure:
            # 戻り値が true・false・null の定数で分かれる手続き (「消せたか」を返す手続き等): 道を合流させず、戻り値ごとに分けて返す
            groups = {}
            for s_, p_ in [(x, y) for x, y in rets if not x.dead] + ([(out, NONE)] if live_out else []):
                gk = p_ if p_ in (("const", "true"), ("const", "false"), NONE) else "other"
                groups.setdefault(gk, []).append((s_, p_))
            if len(groups) > 1:
                res = []
                for gk, items in groups.items():
                    g = merge([x for x, _y in items])
                    rp_ = items[0][1]
                    for _x, y in items[1:]:
                        rp_ = pjoin(rp_, y)
                    g.locals_in((set(saved[0]), set(saved[1]), dict(saved[2]), set(saved[3])))
                    g.dead = False
                    if mutates:
                        for a in arg_exprs:
                            if a[0] == "l":
                                self.wipe(g, a[1])
                    res.append((g, rp_))
                st.dead = True      # 元の状態は使わない (分けた状態が続きを流す)
                return res
        rp = None
        for _s, p in rets:
            rp = p if rp is None else pjoin(rp, p)
        if live_out:
            rp = NONE if rp is None else pjoin(rp, NONE)
        st.assign(m)
        st.locals_in(saved)
        st.dead = False
        if mutates:
            for a in arg_exprs:
                if a[0] == "l":
                    self.wipe(st, a[1])
        if unsure and rp is not None and rp[0] in ("const", "none"):
            rp = MOUTH
        return rp if rp is not None else MOUTH

    # ---- 段 ----
    def block(self, steps, st, fx, path, start=0):
        if not isinstance(steps, list):
            raise FigErr("F02", path, "段の並びが一覧でない")
        for i in range(start, len(steps)):
            s = steps[i]
            p = "%s[%d]" % (path, i)
            if st is None or st.dead:
                if st is not None and st.taint:
                    # 未訳の段の後ろ = 元の流れの続き。口は届かないが、図には残す (FORM_FIGURE.md 4 節)。届かない物として流し、枝と式だけを記録する
                    alive = st.copy()
                    alive.dead, alive.taint = False, None
                    self.dead_tail(steps, alive, fx, path, st.taint, start=i)
                    return st
                self.f10_cand.add(p)
                return None
            self.reached.add(p)
            st = self.step(s, st, fx, p, last=(i == len(steps) - 1))
            if isinstance(st, list):
                # 手続きの戻り値で道が分かれた: 分かれた道ごとに、残りの段を流してから合流する
                return join([self.block(steps, x, fx, path, start=i + 1) for x in st])
            if st is not None and st.dead and st.taint and isinstance(s, dict) and s.get("op") != "todo":
                self.sweep(s, st.taint)
        return fin(st)

    def sweep(self, step, taint):
        """未訳に当たって途中で止まった段: 流せなかった中身を、字面で拾う (呼ぶ式・枝の名前)。口は届かない所。"""
        keys, names = set(), set()

        def fe(e):
            if e[0] in ("rows", "write", "audit", "outbox", "enqueue") and len(e) > 1 and isinstance(e[1], str):
                keys.add(e[1])

        def fs(x):
            if isinstance(x.get("branch"), str):
                names.add(x["branch"])
            if x.get("op") == "check":
                names.update(b for b in x.get("branches", []) if isinstance(b, str))

        walk_steps([step], fs)
        walk_exprs(step, fe)
        self.swept_called.setdefault(taint, set()).update(keys)
        self.swept_named |= names

    def dead_inner(self, st, blocks, fx):
        """段の式の途中で未訳に当たった時、その段の中の並びも「届かない所」として流す (枝と式の名前を記録する)。"""
        if not st.taint:
            return
        for steps, path in blocks:
            alive = st.copy()
            alive.dead, alive.taint = False, None
            self.dead_tail(steps, alive, fx, path, st.taint)

    def dead_tail(self, steps, st, fx, path, nb, start=0):
        n0 = len(self.sites)
        self.dead += 1
        raises = []
        fxd = Fx(proc=fx.proc, raises=raises, rets=[], loop=({"breaks": [], "conts": []} if fx.loop is not None else None), top=fx.top, inloop=fx.inloop, caught=fx.caught)
        try:
            self.block(steps, st, fxd, path, start=start)
            for r in raises:
                if r.branch is not None:
                    b = self.branches.get(r.branch)
                    self.term(r.branch, r.st, r.path, r.op, extra_must=[FRAME_DENY] if (r.op == "fail" and b is not None and b.get("status") == 403) else ())
        finally:
            self.dead -= 1
        self.dead_called.setdefault(nb, set()).update(x["key"] for x in self.sites[n0:])

    def need_local(self, nm, st, path):
        if nm not in st.dmay and not self.dead:
            self.err("F12", path, "値 %s を、定義の前に使う (どの道でも定義されていない)" % nm)

    def is_403(self, s):
        b = self.branches.get(s.get("branch"))
        return b is not None and b.get("status") == 403

    def check_name(self, b, name, path):
        """行・書く式の結果から、名前で読む: 行は、その読む式の cols に在る列だけ。書く式の結果は rowcount だけ (出し手が固定で作る)。"""
        if b[0] == "row":
            ex_ = self.exprs.get(b[1])
            if ex_ is not None and name not in (ex_.get("cols") or []) and name not in b[2]:
                self.err("F52", path, "式 %s の行から読む列 %s が、その式の cols %s に無い" % (b[1], name, list(ex_.get("cols") or [])))
        elif b[0] == "wres" and name != "rowcount":
            self.err("F53", path, "書く式 %s の結果から読む名前 %s は、在るのは rowcount だけ" % (b[1], name))

    def end_shape(self, v, st):
        """成功の end が返す値の形。("dict", {鍵: 型 か None}) か ("unknown",)。型 = 応答の欄の型の名前 (分からなければ None)。"""
        def typ(x):
            if isinstance(x, list) and x and x[0] == "c" and len(x) > 1:
                y = x[1]
                if isinstance(y, bool):
                    return "bool"
                if isinstance(y, int):
                    return "int"
                if isinstance(y, float):
                    return "float"
                if isinstance(y, str):
                    return "str"
                return "null" if y is None else None
            if isinstance(x, list) and len(x) > 1 and x[0] == "l":
                pv = st.prov.get(x[1], MOUTH)
                return "list" if pv[0] == "rows" else "object" if pv[0] == "wres" else None
            return None

        def const_key(kv):
            return isinstance(kv, list) and len(kv) == 2 and isinstance(kv[0], list) and len(kv[0]) == 2 and kv[0][0] == "c" and isinstance(kv[0][1], str)

        if isinstance(v, list) and len(v) == 2 and v[0] == "dict" and isinstance(v[1], list) and all(const_key(kv) for kv in v[1]):
            return ("dict", {kv[0][1]: typ(kv[1]) for kv in v[1]})
        if isinstance(v, list) and len(v) == 2 and v[0] == "l" and st.prov.get(v[1], MOUTH)[0] == "wres":
            return ("dict", {"rowcount": "int"})
        return ("unknown",)

    def term(self, branch, st, path, op, extra_must=(), end_shape=None):
        o = dict(branch=branch, path=path, op=op, end_shape=end_shape, p403=set(st.p403), indec=st.indec, must=list(st.must) + [x for x in extra_must if x not in st.must], called=set(st.called) | set(extra_must),
                 owed=set(st.owed), wrote=set(st.wrote), gates=set(st.gates))
        (self.dead_occ if self.dead else self.occ).setdefault(branch, []).append(o)

    def step(self, s, st, fx, path, last=False):
        if not isinstance(s, dict) or s.get("op") not in STEP_OPS:
            raise FigErr("F02", path, "段の形でない (op が無い・知らない)")
        op = s["op"]
        self.n_steps += 1
        self.kind("s:" + op)
        if op in MAIN_TOP_ONLY and not fx.top:
            self.err("F44", path, "段 %s は、main の一番上の並びにだけ置ける" % op)
        if op == "authz":
            if path != "main[0]":
                self.err("F45", path, "authz は、main の最初の段")
            gl = s["gates"]
            for gk in gl:
                g = self.gates.get(gk)
                if g is None or g["kind"] not in AUTHZ_GATES:
                    self.err("F45", path, "authz が挙げた門 %s が、契約の権限の門でない" % gk)
            self.call(s["expr"], "authz", [], st, fx, path, nargs_given=0)
            st.facts = set(gl)
            return st
        if op == "gate":
            gk = s["gate"]
            g = self.gates.get(gk)
            if g is None:
                self.err("F30", path, "図の門 %s が、契約に無い" % gk)
                return st
            if g["kind"] not in STEP_GATES:
                self.err("F45", path, "門 %s (%s) は、図の段にしない (枠か土台が見る門)" % (gk, g["kind"]))
                return st
            extra = []
            if g["kind"] in VIA_GATES:
                # via の門: 事実は、契約の読む式 (via) が運ぶ。断る時は、(在れば) 断る時の監査の式 → 枠の拒否の監査 → 門の枝
                via = s.get("via")
                ve = self.exprs.get(via) if via else None
                if via is None:
                    self.err("F45", path, "via の門 %s の段に、門の事実を運ぶ式 (via) が無い" % gk)
                elif ve is None or ve["rw"] != "r":
                    self.err("F20", path, "門 %s の via %s が、契約の読む式でない" % (gk, via))
                elif via not in st.must:
                    self.err("F45", path, "門 %s の事実を運ぶ式 %s を、まだ呼んでいない" % (gk, via))
                col = s.get("col")
                if col is None or s.get("deny") is None:
                    self.err("F45", path, "via の門 %s の段に、判定の列 (col) か、断る値 (deny) が無い" % gk)
                elif ve is not None and col not in ve.get("cols", []):
                    self.err("F20", path, "門 %s の判定の列 %s が、式 %s の列に無い" % (gk, col, via))
                if ("would_audit" in s) != ("would" in s):
                    self.err("F45", path, "門 %s の段: would (通すが、記録を残す値) と would_audit は、一緒に書く" % gk)
                for fld in ("deny_audit", "would_audit"):
                    ak = s.get(fld)
                    if ak is None:
                        continue
                    ae = self.exprs.get(ak)
                    if ae is None or ae["rw"] != "a":
                        self.err("F20", path, "門 %s の %s %s が、契約の監査の式でない" % (gk, fld, ak))
                        continue
                    want_eq = s.get("deny" if fld == "deny_audit" else "would")
                    if not any(a.get("expr") == via and a.get("col") == s.get("col") and a.get("eq") == want_eq for a in ae.get("after", []) + ae.get("after_any", [])):
                        self.err("F24", path, "門 %s の %s %s は、門の事実を運ぶ式 %s の列 %s が %r の時 (after の col・eq) でなければならない" % (gk, fld, ak, via, s.get("col"), want_eq))
                    self.sites.append(dict(key=ak, how="audit", path=path, prov=[], must=list(st.must), inloop=False, proc=fx.proc, dead=self.dead > 0))
                    self.maxcnt[ak] = max(self.maxcnt.get(ak, 0), 1)
                    if fld == "deny_audit":
                        extra.append(ak)
            else:
                if any(k in s for k in ("via", "col", "deny", "would", "deny_audit", "would_audit")):
                    self.err("F45", path, "via・col・deny・would・deny_audit・would_audit は、via の門の段にだけ書く (門 %s は %s)" % (gk, g["kind"]))
                if st.facts is None or gk not in st.facts:
                    self.err("F45", path, "門 %s の事実を、まだ読んでいない (authz の gates に無い)" % gk)
            self.gate_steps.append(gk)
            br = [b["key"] for b in self.c.get("branches", []) if b.get("by") == "gate" and b.get("gate") == gk]
            self.term(br[0] if br else "?gate:" + gk, st, path, "gate", extra_must=extra + [FRAME_DENY])
            st.gates.add(gk)
            wa = s.get("would_audit") if g["kind"] in VIA_GATES else None
            if wa is not None and wa in self.exprs:
                st.called.add(wa)            # 門は通すが、記録だけ残す時に呼ぶ (呼ぶかは、門の事実の値に依る = may)
                st.cnt[wa] = max(st.cnt.get(wa, 0), 1)
            return st
        if op == "in":
            ref = s["field"]
            fld = self.fields.get(ref)
            if fld is None or fld["in"] not in ("path", "query", "header"):
                self.err("F41", path, "入力の欄 %s が、契約 (path・query・header) に無い" % ref)
            st.dmust.add(s["to"]); st.dmay.add(s["to"]); st.prov[s["to"]] = ("input", ref)
            st.tin.add(s["to"])
            return st
        if op == "body":
            if self.c.get("input", {}).get("body", {}).get("media") != "json":
                self.err("F41", path, "契約の本文が json でないのに、図が本文を読む")
            if s["fields"] is not None:
                for nm in s["fields"]:
                    if "body." + nm not in self.fields:
                        self.err("F41", path, "本文の欄 %s が、契約に無い" % nm)
                missing = [k[5:] for k, v in self.fields.items() if v["in"] == "body" and "." not in k[5:] and "[" not in k[5:] and k[5:] not in s["fields"]]
                if missing and not self.lenient:
                    self.err("F41", path, "契約の本文の欄 %s を、図が検査しない" % missing)
            st.dmust.add(s["to"]); st.dmay.add(s["to"]); st.prov[s["to"]] = ("body",)
            st.tin.add(s["to"])
            return st
        if op == "check":
            for bk in s["branches"]:
                b = self.branches.get(bk)
                if b is None and not self.lenient:
                    self.err("F30", path, "図の終わりの枝 %s が、契約に無い" % bk)
                elif b is not None and b.get("by") != "input":
                    self.err("F30", path, "check の枝 %s は、入力の枝 (by: input) でなければならない" % bk)
                self.term(bk, st, path, "check")
            return st
        if op == "norm":
            self.need_local(s["local"], st, path)
            keep = st.prov.get(s["local"], MOUTH)
            self.call_proc(s["proc"], [keep], [["c", None]], st, fx, path)
            st.prov[s["local"]] = keep
            return st
        if op == "set":
            v = s["v"]
            if isinstance(v, list) and len(v) == 3 and v[0] == "callfn" and isinstance(v[2], list):
                self.n_exprs += 1
                self.kind("e:callfn")
                provs = [self.ev(x, st, fx, path) for x in v[2]]
                p = self.call_proc(v[1], provs, v[2], st, fx, path, split=True)
                if isinstance(p, list):
                    outs = []
                    tv = self.tainted(v, st)
                    for g, gp in p:
                        g.dmust.add(s["to"]); g.dmay.add(s["to"]); g.prov[s["to"]] = gp
                        (g.tin.add if tv else g.tin.discard)(s["to"])
                        outs.append(g)
                    return outs
            else:
                p = self.ev(v, st, fx, path)
            if st.dead:
                return fin(st)
            st.dmust.add(s["to"]); st.dmay.add(s["to"]); st.prov[s["to"]] = p
            (st.tin.add if self.tainted(v, st) else st.tin.discard)(s["to"])
            return st
        if op == "setitem":
            self.ev(s["on"], st, fx, path)
            self.ev(s["key"], st, fx, path)
            self.ev(s["v"], st, fx, path)
            on = s["on"]
            if on[0] == "l":
                p = st.prov.get(on[1], MOUTH)
                if p[0] == "row" and s["key"][0] == "c" and isinstance(s["key"][1], str):
                    newp = ("row", p[1], p[2] | {s["key"][1]})
                    for k, v in list(st.prov.items()):
                        if v == p:
                            st.prov[k] = newp
                else:
                    self.wipe(st, on[1])
            else:
                for k, v in list(st.prov.items()):
                    if v[0] in ("row", "rows", "body"):
                        st.prov[k] = MOUTH
            return fin(st)
        if op == "do":
            self.ev(s["v"], st, fx, path)
            return fin(st)
        if op == "commit":
            return st
        if op == "if":
            self.ev(s["cond"], st, fx, path)
            if st.dead:
                self.dead_inner(st, [(s["then"], path + ".then"), (s["else"], path + ".else")], fx)
                return fin(st)
            ct = self.tainted(s["cond"], st)
            fxa = fx.sub()
            fxa.ctl = getattr(fx, "ctl", False) or ct
            if ct and not arm_fails(s["then"]) and not arm_fails(s["else"]):
                st.indec = True          # 入力の値で、成功へ行き得る道が 2 つに分かれる
            t = truth(s["cond"], st)
            if t is True:
                self.pending_arms.append((s["else"], st.copy(), path + ".else"))
                return self.block(s["then"], st, fxa, path + ".then")
            if t is False:
                self.pending_arms.append((s["then"], st.copy(), path + ".then"))
                return self.block(s["else"], st, fxa, path + ".else")
            a = self.block(s["then"], st.copy(), fxa, path + ".then")
            b = self.block(s["else"], st.copy(), fxa, path + ".else")
            # 片側が「権限の確かめ (403)」で終わる if: 残った側は、その確かめを通った
            for arm, other, key in ((s["then"], b, ".then"), (s["else"], a, ".else")):
                if arm and isinstance(arm[-1], dict) and arm[-1].get("op") == "fail" and self.is_403(arm[-1]) and other is not None and not other.dead:
                    other.p403.add("%s%s[%d]" % (path, key, len(arm) - 1))
            return join([a, b])
        if op in ("for", "while"):
            if op == "for":
                self.ev(s["in"], st, fx, path)
                if st.dead:
                    self.dead_inner(st, [(s["do"], path + ".do")], fx.sub(loop={"breaks": [], "conts": []}))
                    return fin(st)
            entry = st.copy()
            cur = st
            res = None
            const_true = op == "while" and s["cond"] in (["c", True], ["c", 1])
            for _round in range(2):
                loop = {"breaks": [], "conts": []}
                fx2 = fx.sub(loop=loop, inloop=True)
                w = cur.copy()
                if op == "while":
                    self.ev(s["cond"], w, fx2, path)
                after_cond = w.copy()
                if op == "for":
                    self.define_target(s["to"], w, path)
                out = self.block(s["do"], w, fx2, path + ".do") if not w.dead else None
                nxt = merge([entry, out] + loop["conts"])
                exits = list(loop["breaks"])
                if not const_true:
                    exits.append(after_cond if op == "while" else nxt)
                res = merge(exits)
                cur = nxt if nxt is not None else entry
            if res is None:
                return fin(out)
            if op == "for":
                # 0 回なら、受ける名前は定義されない
                res.must = [k for k in res.must if k in entry.must]
            return res
        if op in ("break", "continue"):
            if fx.loop is None:
                self.err("F46", path, "%s が、繰り返しの外に在る" % op)
                return None
            fx.loop["breaks" if op == "break" else "conts"].append(st)
            return None
        if op == "return":
            if fx.proc is None:
                self.err("F44", path, "return は手続きの中だけ (main は end で終わる)")
                return None
            p = self.ev(s["v"], st, fx, path) if "v" in s else NONE
            if not st.dead:
                fx.rets.append((st, p))
                return None
            return fin(st)
        if op == "end":
            if fx.proc is not None:
                self.err("F44", path, "end は main の中だけ (手続きは return)")
                return None
            if "v" in s:
                self.ev(s["v"], st, fx, path)
                if st.dead:
                    return fin(st)
            elif not (fx.top and last):
                self.err("F44", path, "値の無い end は、main の最後の段にだけ置ける")
            self.term(s["branch"], st, path, "end", end_shape=self.end_shape(s.get("v"), st) if "v" in s else ("none",))
            return None
        if op == "fail" and "branch" not in s:
            # 枝の無い fail = try が必ず捕まえる raise (応答にならない)。状態 code と error code は、図が持つ
            if not (isinstance(s.get("status"), int) and isinstance(s.get("code"), str)):
                raise FigErr("F02", path, "fail は、branch か、status と code の組のどちらかを持つ")
            self.ev(s["msg"], st, fx, path)
            self.ev(s["det"], st, fx, path)
            if st.dead:
                return fin(st)
            fx.raises.append(Raised(1, st, None, path, "fail_inline"))
            return None
        if op == "fail":
            if "status" in s or "code" in s:
                raise FigErr("F02", path, "branch を持つ fail に、status・code は書かない (契約の枝から出る)")
            fxm = fx.sub()
            fxm.in_msg, fxm.n_text, fxm.text_args = True, 0, 0
            self.ev(s["msg"], st, fxm, path)
            self.ev(s["det"], st, fx, path)
            if st.dead:
                return fin(st)
            b = self.branches.get(s["branch"])
            if fxm.n_text > 1:
                self.err("F40", path, "fail の msg に、text が 2 つ以上在る")
            if b is not None and b.get("text"):
                t = b["text"]
                td = self.common["texts"].get(t[2:]) if t.startswith("c.") else self.c.get("texts", {}).get(t)
                if td is not None:
                    if fxm.n_text == 1 and td["n"] != fxm.text_args:
                        self.err("F40", path, "文言 %s に差し込む数は %d だが、図は %d 個を渡す" % (t, td["n"], fxm.text_args))
                    if fxm.n_text == 0 and not (td["n"] == 1 and td["s"] == "{0}"):
                        self.err("F40", path, "fail の msg が、枝の文言 %s を使っていない (全部が口の値なら、文言は {0})" % t)
            if self.is_403(s) and not self.dead:
                self.sites403.add(path)
                if getattr(fx, "ctl", False):
                    self.err("F38", path, "権限の確かめ (403 で終わる段) に行くかどうかが、入力の欄の値で決まる (判定に使ってよいのは、券・定数・DB の行だけ)")
            fx.raises.append(Raised(1, st, s["branch"], path, "fail"))
            return None
        if op == "raise":
            if s["type"] not in EXC or EXC[s["type"]] < 2:
                raise FigErr("F02", path, "raise の型 %r を知らない" % (s["type"],))
            fx.raises.append(Raised(EXC[s["type"]], st, s["branch"], path, "raise"))
            return None
        if op == "todo":
            fx.raises.append(Raised(9, st, s["branch"], path, "todo"))
            t = st.copy()
            t.dead, t.taint = True, s["branch"]
            return t
        if op == "reraise":
            if fx.caught is None:
                self.err("F47", path, "reraise が、catch の外に在る")
                return None
            for r in fx.caught:
                fx.raises.append(Raised(r.etype, st, r.branch, r.path if r.branch else path, r.op, r.implicit))
            return None
        if op == "try":
            entry = st.copy()
            body_r = []
            out = self.block(s["do"], st, fx.sub(raises=body_r), path + ".do")
            if out is not None and not out.dead:
                out = self.block(s["else"], out, fx.sub(), path + ".else")
            # 本体のどこかまで進んだ状態 (暗黙の道の入口): must・門は入口のまま・呼んだ式と定義は「かもしれない」
            reach = [r.st for r in body_r] + ([out] if out is not None and not out.dead else [])
            imp = merge([entry], soft=reach)
            imp.must, imp.gates, imp.dmust, imp.owed = list(entry.must), set(entry.gates), set(entry.dmust), set(entry.owed)
            for k in list(imp.prov):
                if imp.prov[k] != entry.prov.get(k):
                    imp.prov[k] = MOUTH
            hard_outs, soft_outs = [out], []
            unmatched = list(body_r)
            for hi, h in enumerate(s["catch"]):
                types = []
                for t in h["types"]:
                    if t not in EXC:
                        raise FigErr("F02", path, "catch の型 %r を知らない" % (t,))
                    types.append(EXC[t])
                mine = [r for r in unmatched if r.etype != 9 and (0 in types or r.etype in types)]
                self.caught_named.update(r.branch for r in mine if r.branch)
                unmatched = [r for r in unmatched if r not in mine]
                explicit = [r for r in mine if not r.implicit]
                hs = merge([r.st for r in explicit]) if explicit else imp.copy()
                if explicit:
                    hs = merge([hs], soft=[imp])
                    # 局所の値は、本体の途中の状態: 定義は入口の分だけが確か
                    hs.dmust = set(entry.dmust) | (hs.dmust & set.intersection(*[r.st.dmust for r in explicit]))
                if h.get("as"):
                    hs.dmust.add(h["as"]); hs.dmay.add(h["as"]); hs.prov[h["as"]] = MOUTH
                caught = list(mine) + [Raised(-1, imp, None, path, "implicit", True)]
                ho = self.block(h["do"], hs, fx.sub(caught=caught), "%s.catch[%d]" % (path, hi))
                if explicit:
                    hard_outs.append(ho)
                else:
                    soft_outs.append(ho)
                    if ho is not None and (set(imp.owed) or imp.wrote) and not self.lenient:
                        pass
                    if ho is not None:
                        self.info("I07", "%s.catch[%d]" % (path, hi), "段の実行時の失敗を握り潰して先へ進む道 (暗黙の道)。この道は must の計算に入れていない")
            for r in unmatched:
                fx.raises.append(r)
            return join(hard_outs, soft=soft_outs)
        raise FigErr("F02", path, "知らない段 %r" % (op,))

    # ---- 全体 ----
    def run(self):
        f, c = self.f, self.c
        if f.get("contract") != c.get("id"):
            self.err("F03", "/contract", "図の contract %r が、契約の id %r と違う" % (f.get("contract"), c.get("id")))
        if f.get("contract_rev") != c.get("rev"):
            self.err("F03", "/contract_rev", "図の contract_rev %r が、契約の rev %r と違う" % (f.get("contract_rev"), c.get("rev")))
        if c.get("kind") not in ("read", "write"):
            self.err("F03", "/frame", "枠 http_tx1 は、読む型・書く型だけ")
        names = set()
        for p in f["procs"]:
            if p["name"] in names:
                self.err("F43", "/procs", "手続きの名前 %s が 2 つ在る" % p["name"])
            names.add(p["name"])
            p["_mutates"] = None
            self.procs[p["name"]] = p
        for p in f["procs"]:
            p["_mutates"] = proc_mutates(p, self.procs, set())
            p["_reads"] = proc_reads(p, self.procs, set())
        st = St()
        st.must, st.called, st.cnt = [FRAME_FIRST], {FRAME_FIRST}, {FRAME_FIRST: 1}
        fx = Fx(proc=None, raises=[], rets=None, loop=None, top=True)
        try:
            steps = f["main"]["steps"]
            has_gate = any(isinstance(s, dict) and s.get("op") == "gate" and self.gates.get(s.get("gate"), {}).get("kind") in AUTHZ_GATES for s in steps)
            self.gate_vias = {s.get("via") for s in steps if isinstance(s, dict) and s.get("op") == "gate" and s.get("via")}
            if has_gate and not (steps and steps[0].get("op") == "authz"):
                self.err("F45", "main[0]", "門の段が在るのに、最初の段が authz でない")
            out = self.block(steps, st, fx, "main")
            # 条件を畳んで 1 度も流さなかった並びは、条件を知らない物として流す (枝と式を取りこぼさない為)
            guard = 0
            while self.pending_arms and guard < 200:
                guard += 1
                arm, ast_, apath = self.pending_arms.pop(0)
                if arm and (apath + "[0]") not in self.reached:
                    self.block(arm, ast_, Fx(proc=None, raises=fx.raises, rets=[], loop={"breaks": [], "conts": []}, top=False), apath)
            for p_ in sorted(self.f10_cand - self.reached):
                self.err("F10", p_, "届かない段")
            if out is not None and not out.dead:
                self.err("F11", "main", "終わらない道: main の最後まで来て、end・fail が無い (値なしで成功なら、最後に end を置く)")
            for r in fx.raises:
                if r.op == "fail_inline":
                    self.err("F30", r.path, "枝の無い fail が、try に捕まらずに、応答まで届く道が在る (契約の枝を指す)")
                extra = []
                b = self.branches.get(r.branch) if r.branch else None
                if r.op == "fail" and b is not None and b.get("status") == 403:
                    extra = [FRAME_DENY]
                if r.branch is not None:
                    self.term(r.branch, r.st, r.path, r.op, extra_must=extra)
            changed = True
            while changed:
                changed = False
                for p in f["procs"]:
                    if p["name"] not in self.used_procs:
                        self.used_procs.add(p["name"])
                        changed = True
                        self.info("I43", "proc:%s" % p["name"], "口が届く所からは呼ばれない手続き (届かない所として流した)")
                        s0 = St()
                        s0.must, s0.called, s0.cnt = [FRAME_FIRST], {FRAME_FIRST}, {FRAME_FIRST: 1}
                        s0.gates = {gk for gk, g in self.gates.items() if g["kind"] in STEP_GATES}
                        s0.dmust, s0.dmay = set(p["params"]), set(p["params"])
                        self.stack.append(p["name"])
                        self.dead_tail(p["steps"], s0, Fx(proc=p["name"], raises=[], rets=[], loop=None, top=False), "proc:%s" % p["name"], "*")
                        self.stack.pop()
        except FigErr as e:
            self.err(e.code, e.path, e.msg)
            return self
        except RecursionError:
            self.err("F02", "/", "入れ子が深すぎる")
            return self
        self.check_differs()
        if not self.lenient:
            self.cross()
        return self

    def check_differs(self):
        """元と違える所の宣言 (differs) と、段の印 (fix) の辻褄。"""
        ds = {d["id"]: d for d in self.f.get("differs", [])}
        if len(ds) != len(self.f.get("differs", [])):
            self.err("F50", "/differs", "宣言の id が重なっている")
        used = set()

        def fs(s_):
            for x in s_.get("fix", []):
                used.add(x)
                if x not in ds:
                    self.err("F50", "/differs", "段の印 %s が指す宣言が無い" % x)

        walk_steps(self.f["main"]["steps"], fs)
        for p_ in self.f["procs"]:
            walk_steps(p_["steps"], fs)
        for k, d in ds.items():
            if k not in used and not d.get("removed") and not d.get("contract_at"):
                self.err("F50", "/differs/%s" % k, "宣言 %s が、どの段も指さず、消した段も、契約の欄も挙げていない" % k)

    def check_output(self, b, o):
        """成功の枝へ行く end の値と、契約の応答の形 (outputs[枝の out]) が同じ事を言う。閉じた形 (open: false) は鍵が丁度同じ、開いた形は欄を全部含む。型は、分かる所を比べる。"""
        if b.get("by") != "ok":
            return
        out = b.get("out")
        od = (self.c.get("outputs") or {}).get(out) if out else None
        if od is None:
            self.err("F51", o["path"], "成功の枝 %s に、応答の形 (out) が無い" % b["key"])
            return
        shape = o.get("end_shape") or ("unknown",)
        if od.get("media") == "empty":
            if shape != ("none",):
                self.err("F51", o["path"], "応答の形 %s は空 (media: empty) なのに、end が値を返す" % out)
            return
        if shape[0] != "dict":
            self.err("F51", o["path"], "成功の end の値の鍵が、検査で決まらない (定数の鍵の dict か、書く式の結果にする)")
            return
        got = shape[1]
        want = {f["name"]: f for f in od.get("fields") or []}
        missing, extra = sorted(set(want) - set(got)), sorted(set(got) - set(want))
        if missing or (extra and not od.get("open")):
            self.err("F51", o["path"], "end が返す鍵 %s が、応答の形 %s の欄 %s と違う (open: %s)" % (sorted(got), out, sorted(want), bool(od.get("open"))))
        for n in sorted(set(want) & set(got)):
            t, ft = got[n], want[n].get("type")
            if t is None or ft in (None, "any"):
                continue
            if t == "null":
                if not want[n].get("nullable"):
                    self.err("F51", o["path"], "end が欄 %s に null を返すが、応答の形は nullable: false" % n)
            elif t != ft and not (t == "int" and ft == "float"):
                self.err("F51", o["path"], "end が欄 %s に返す値の型 %s が、応答の形の型 %s と違う" % (n, t, ft))

    def cross(self):
        """契約との突き合わせ (道を流し終えた後の分)。"""
        c = self.c
        idg = None
        for g in c["gates"]:
            if self.common["gate_kinds"].get(g["kind"], {}).get("identity"):
                idg = g
        if idg is None or idg["kind"] != "login":
            self.err("F03", "/frame", "枠 http_tx1 は、身元の門が login の操作だけ")
        ok_status = set()
        for bk, occs in self.occ.items():
            b = self.branches.get(bk)
            if b is None:
                for o in occs:
                    self.err("F30", o["path"], "図の終わりの枝 %s が、契約に無い" % bk)
                continue
            for o in occs:
                op = o["op"]
                by = b["by"]
                built_ = b.get("built", True) is not False        # 図が作った終わり方 (todo 以外) へ行く枝は、契約も built: true と言う
                okkind = {"end": by == "ok" and built_, "fail": by in ("state", "input") and built_, "todo": b.get("built") is False,
                          "raise": by == "state" and b.get("status") == 500 and built_, "check": by == "input" and built_, "gate": by == "gate" and built_}[op]
                if not okkind:
                    self.err("F30", o["path"], "段 %s の終わり方と、契約の枝 %s (by: %s・built: %s・status: %s) が合わない" % (op, bk, by, b.get("built"), b.get("status")))
                if op == "todo":
                    for k in sorted(self.dead_called.get(bk, set()) | self.swept_called.get(bk, set())):
                        if k not in set(b["must"]) | set(b["may"]):
                            self.err("F34", o["path"], "未訳の枝 %s の後ろで呼ぶ式 %s が、枝の must / may に無い" % (bk, k))
                if op == "end":
                    ok_status.add(b.get("status"))
                    self.check_output(b, o)
                # 枝の「必ず呼ぶ式」を、その枝へ行く全部の道が呼ぶ
                for k in b["must"]:
                    if k not in o["must"]:
                        self.err("F34", o["path"], "枝 %s の必ず呼ぶ式 %s を、この道は必ずは呼ばない" % (bk, k))
                allowed = set(b["must"]) | set(b["may"])
                for k in sorted(o["called"]):
                    if k not in allowed:
                        self.err("F34", o["path"], "枝 %s の道が、枝の must / may に無い式 %s を呼ぶ" % (bk, k))
                # 呼ぶ順
                pos = {k: i for i, k in enumerate(o["must"])}
                seq = [k for k in b["must"] if k in pos]
                if [pos[k] for k in seq] != sorted(pos[k] for k in seq):
                    self.err("F34", o["path"], "枝 %s の must の順 %s が、図の呼ぶ順 %s と違う" % (bk, b["must"], o["must"]))
                # 書く式を呼んだ道は、必ず監査の式を呼ぶ
                if op == "end" and o["owed"]:
                    self.err("F35", o["path"], "書く式を呼んだのに、監査 %s を書く式を呼ばずに成功で終わる道が在る" % sorted(o["owed"]))
                # 門を全部通ってから成功で終わる
                if op == "end":
                    for gk, g in self.gates.items():
                        if g["kind"] in STEP_GATES and gk not in o["gates"]:
                            self.err("F33", o["path"], "門 %s を通らずに、成功で終わる道が在る" % gk)
        for bk, occs in self.dead_occ.items():
            if bk in self.occ:
                continue
            b = self.branches.get(bk)
            if b is None:
                for o in occs:
                    self.err("F30", o["path"], "図の終わりの枝 %s が、契約に無い" % bk)
                continue
            if b.get("built") is not False:
                self.err("F30", occs[0]["path"], "枝 %s は、未訳の段の後ろでしか終わらない (口は届かない) のに、契約は built: true" % bk)
            for o in occs:
                okkind = {"end": b["by"] == "ok", "fail": b["by"] in ("state", "input"), "todo": True, "raise": b["by"] == "state", "check": b["by"] == "input", "gate": b["by"] == "gate"}[o["op"]]
                if not okkind:
                    self.err("F30", o["path"], "段 %s の終わり方と、契約の枝 %s (by: %s) が合わない" % (o["op"], bk, b["by"]))
                allowed = set(b["must"]) | set(b["may"])
                for k in sorted(o["called"]):
                    if k not in allowed:
                        self.err("F34", o["path"], "枝 %s の道が、枝の must / may に無い式 %s を呼ぶ" % (bk, k))
                for k in b["must"]:
                    if k not in o["must"]:
                        self.err("F34", o["path"], "枝 %s の必ず呼ぶ式 %s を、この道は必ずは呼ばない" % (bk, k))
        # 入力の値で分かれた道が、ほかの成功の道が通る権限の確かめを、通らずに成功で終わらない
        ends_ = [o for occs in self.occ.values() for o in occs if o["op"] == "end"]
        for o in ends_:
            if not o["indec"]:
                continue
            for site in sorted(self.sites403):
                if site not in o["p403"] and any(site in o2["p403"] for o2 in ends_):
                    self.err("F38", o["path"], "入力の値で分かれた道が、権限の確かめ %s を通らずに、成功で終わる (ほかの成功の道は通る)" % site)
        if len(ok_status) > 1:
            self.err("F48", "/branches", "成功の枝の状態 code が 1 つでない %s (枠は 1 つしか持てない)" % sorted(ok_status, key=str))
        # 契約の枝は、全部、図に終わりとして在る
        for b in c["branches"]:
            if b["by"] == "gate":
                g = self.gates.get(b["gate"])
                if g is not None and g["kind"] in STEP_GATES and b["key"] not in self.occ:
                    self.err("F31", "/branches/%s" % b["key"], "契約の門の枝 %s が、図に無い (門 %s の段が無い)" % (b["key"], b["gate"]))
                if g is not None and g is idg:
                    if b["must"] != [FRAME_FIRST] or b["may"] != [FRAME_UNAUTH]:        # 券が無効なら、枠は必ず c.audit_auth を呼べる (may)。宣言から落とすと、書く監査を契約が言わない
                        self.err("F34", "/branches/%s" % b["key"], "身元の門の枝は、枠が呼ぶ式だけ (must: c.ctx・may: c.audit_auth)")
                    if b.get("built") is not True:                                    # 身元の門の枝は、枠が必ず作る (流れの段ではないので、終わり方の突き合わせには出ない)
                        self.err("F30", "/branches/%s" % b["key"], "身元の門の枝 %s は、枠が必ず作るのに、契約は built: %s" % (b["key"], b.get("built")))
            elif b["key"] not in self.occ and b["key"] not in self.dead_occ:
                if b["key"] in self.caught_named:
                    self.err("F31", "/branches/%s" % b["key"], "契約の枝 %s の fail は、全部 try が捕まえる (応答にならない)。枝にせず、fail に status と code を書く" % b["key"])
                elif b["key"] not in self.swept_named:
                    self.err("F31", "/branches/%s" % b["key"], "契約の枝 %s が、図に終わりとして無い" % b["key"])
                elif b.get("built") is not False:
                    self.err("F30", "/branches/%s" % b["key"], "枝 %s は、未訳の段の先にしか無い (口は届かない) のに、契約は built: true" % b["key"])
        # 回数の上限
        for k, n in self.maxcnt.items():
            e = self.exprs.get(k)
            if e is not None and n > e["max_calls"] and not (n >= INF and e["max_calls"] > 1):
                self.err("F25", "/exprs/%s" % k, "式 %s を、1 本の道で %s 回呼ぶが、契約の max_calls は %d" % (k, "何回も (繰り返しの中)" if n >= INF else n, e["max_calls"]))
        # 契約の式は、全部、図が呼ぶ
        called = {s["key"] for s in self.sites}
        for v in self.swept_called.values():
            called |= v
        for k in self.exprs:
            if k not in called:
                self.err("F26", "/exprs/%s" % k, "契約の式 %s を、図はどこでも呼ばない" % k)
        # 部品
        for p in sorted(self.used_parts):
            if p not in self.parts:
                self.err("F36", "/parts", "契約が宣言していない部品 %s を、図が使う" % p)
        for p in sorted(self.parts - self.used_parts):
            self.info("I36", "/parts", "契約が宣言した部品 %s を、図は使わない" % p)
        # 入力の欄
        read_in = set()
        walk_steps(self.f["main"]["steps"], lambda s: read_in.add(s["field"]) if s.get("op") == "in" else None)
        for ref, fld in self.fields.items():
            if fld["in"] in ("path", "query", "header") and ref not in read_in:
                self.info("I41", "/input/%s" % ref, "契約の入力の欄 %s を、図は読まない" % ref)


def walk_steps(steps, fn):
    for s in steps:
        if not isinstance(s, dict):
            continue
        fn(s)
        for k in ("then", "else", "do"):
            if isinstance(s.get(k), list):
                walk_steps(s[k], fn)
        for h in s.get("catch", []) if isinstance(s.get("catch"), list) else []:
            if isinstance(h, dict) and isinstance(h.get("do"), list):
                walk_steps(h["do"], fn)


def walk_exprs(x, fn):
    """段・式の中の、全部の式に fn を当てる。"""
    if isinstance(x, list):
        if x and isinstance(x[0], str):
            fn(x)
        for y in x:
            walk_exprs(y, fn)
    elif isinstance(x, dict):
        for k, y in x.items():
            if k not in ("note", "why"):
                walk_exprs(y, fn)


def arm_fails(steps):
    """その並びの、どの道も、成功へ行かない (fail・raise・reraise で終わる) か。"""
    if not steps or not isinstance(steps[-1], dict):
        return False
    last = steps[-1]
    if last.get("op") in ("fail", "raise", "reraise"):
        return True
    if last.get("op") == "if":
        return arm_fails(last.get("then") or []) and arm_fails(last.get("else") or [])
    return False


def proc_reads(p, procs, seen):
    """手続きが、読む式を呼ぶか (戻り値を「DB の行から来た値」と見てよいか)。"""
    if p["name"] in seen:
        return False
    seen.add(p["name"])
    hit = []

    def fe(e):
        if e[0] == "rows":
            hit.append(1)
        if e[0] == "callfn" and len(e) > 1 and e[1] in procs and proc_reads(procs[e[1]], procs, seen):
            hit.append(1)

    walk_exprs(p["steps"], fe)
    return bool(hit)


def proc_mutates(p, procs, seen):
    """手続きが、受けた値の中身を書き換えるかもしれないか (setitem・書き換える method・そういう手続きを呼ぶ)。"""
    if p["name"] in seen:
        return False
    seen.add(p["name"])
    hit = []

    def fs(s):
        if s.get("op") == "setitem":
            hit.append(1)

    def fe(e):
        if e[0] == "meth" and len(e) > 1 and e[1] in MUTATING:
            hit.append(1)
        if e[0] == "callfn" and len(e) > 1 and e[1] in procs and proc_mutates(procs[e[1]], procs, seen):
            hit.append(1)

    walk_steps(p["steps"], fs)
    walk_exprs(p["steps"], fe)
    return bool(hit)


def truth(cond, st):
    """条件が、値の出どころだけで決まるか (手続きが返した true・false・null を受けた値を、すぐ調べる形)。決まらなければ None。"""
    if not isinstance(cond, list) or not cond:
        return None
    if cond[0] == "l" and len(cond) == 2:
        p = st.prov.get(cond[1])
        if p == ("const", "true"):
            return True
        if p == ("const", "false") or p == NONE:
            return False
        return None
    if cond[0] == "not" and len(cond) == 2:
        t = truth(cond[1], st)
        return None if t is None else (not t)
    if cond[0] == "cmp" and len(cond) == 4 and cond[1] in ("is", "isnot") and cond[3] == ["c", None] and isinstance(cond[2], list) and cond[2][:1] == ["l"]:
        p = st.prov.get(cond[2][1])
        if p == NONE:
            return cond[1] == "is"
        if p in (("const", "true"), ("const", "false")):
            return cond[1] == "isnot"
    return None


def const_prov(v):
    if v is None:
        return NONE
    if isinstance(v, bool):
        return ("const", "true" if v else "false")
    if isinstance(v, str):
        return ("const", v)
    if isinstance(v, int):
        return ("const", str(v))
    return MOUTH


def attr_prov(b, name, fields):
    if b[0] == "ctx":
        if name == "user_id":
            return ("ticket", "user")
        if name == "tenant_id":
            return ("ticket", "tenant")
        return MOUTH
    if b[0] == "row":
        return MOUTH if name in b[2] else ("col", b[1], name)
    if b[0] == "body":
        fld = fields.get("body." + name)
        if fld is not None and fld["required"] and not fld["nullable"]:
            return ("input", "body." + name)
    return MOUTH


def src_matches(src, got):
    if "input" in src:
        return got == ("input", src["input"])
    if "ticket" in src:
        return got == ("ticket", src["ticket"])
    if "const" in src:
        return got == ("const", src["const"]) or (src["const"] == NULL_ARG and got == NONE)
    if "null" in src:          # 契約の形の改版の案 (bled-contract/2) の書き方
        return got == NONE
    if "col" in src:
        return got == ("col", src["expr"], src["col"])
    if "arg" in src:
        return got == ("arg", src["expr"], src["arg"])
    return True


def prov_text(p):
    return {"mouth": "口が作った値", "input": "入力の欄 %s", "ticket": "券の %s", "const": "定数 %r", "col": "式 %s の列 %s", "arg": "式 %s の引数 %s",
            "row": "式 %s の行", "rows": "式 %s の結果", "ctx": "券の持ち主", "body": "本文", "none": "null"}[p[0]] % tuple(p[1:3] if p[0] in ("col", "arg") else p[1:2])


def prov_to_src(p):
    """図の値の出どころ → 契約の src (対を作る時に使う)。"""
    if p[0] == "input":
        return {"input": p[1]}
    if p[0] == "ticket":
        return {"ticket": p[1]}
    if p[0] == "const":
        return {"const": p[1]}
    if p[0] == "none":
        return {"const": NULL_ARG}
    if p[0] == "col":
        return {"expr": p[1], "col": p[2]}
    if p[0] == "arg":
        return {"expr": p[1], "arg": p[2]}
    return {"mouth": True}


# ───────────────────────── 入口 ─────────────────────────
_SCHEMA_CACHE = None


def load_schema():
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is None:
        _SCHEMA_CACHE = json.loads((HERE / "figure.schema.json").read_text(encoding="utf-8"))
    return _SCHEMA_CACHE


def check_pair(contract, figure, common, schema=None):
    """戻り = (落ちた検査の一覧 [(code, 場所, 文)], 知らせの一覧, Analyzer か None)。"""
    schema = schema or load_schema()
    je = validate(figure, schema, schema)
    if je:
        return [("J", p or "/", m) for p, m in je], [], None
    # Shallow-copy only procs dicts (Analyzer attaches _mutates/_reads) instead of full JSON round-trip!
    fig_copy = dict(figure)
    if "procs" in figure:
        fig_copy["procs"] = [dict(p) for p in figure["procs"]]
    a = Analyzer(contract, fig_copy, common)
    a.run()
    return a.E, a.I, a


def main(argv):
    quiet = "--quiet" in argv
    args = [a for a in argv if not a.startswith("--")]
    common_path = HERE.parent / "contract" / "common.json"
    if "--common" in argv:
        common_path = Path(argv[argv.index("--common") + 1])
        args.remove(argv[argv.index("--common") + 1])
    pairs = []
    if "--dir" in argv:
        d = Path(argv[argv.index("--dir") + 1])
        args.remove(argv[argv.index("--dir") + 1])
        for p in sorted(d.glob("*.figure.json")):
            pairs.append((p.with_name(p.name.replace(".figure.json", ".contract.json")), p))
    else:
        if len(args) % 2 or not args:
            print(__doc__)
            return 2
        pairs = [(Path(args[i]), Path(args[i + 1])) for i in range(0, len(args), 2)]
    common = json.loads(common_path.read_text(encoding="utf-8"))
    schema = load_schema()
    bad = 0
    for cp, fp in pairs:
        try:
            c = json.loads(cp.read_text(encoding="utf-8"))
            f = json.loads(fp.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            bad += 1
            print("NG  %s  読めない: %s" % (fp.name, exc))
            continue
        E, I, a = check_pair(c, f, common, schema)
        if E:
            bad += 1
            print("NG  %s  (%d 件)" % (fp.name, len(E)))
            for code, where, msg in E:
                print("    %-4s %s  %s" % (code, where, msg))
        else:
            print("OK  %s  段 %d・式の木の節 %d・呼ぶ式 %d・終わり %d・知らせ %d" % (fp.name, a.n_steps, a.n_exprs, len({s["key"] for s in a.sites}), sum(len(v) for v in a.occ.values()), len(I)))
        if not quiet:
            for code, where, msg in I:
                print("    (%s) %s  %s" % (code, where, msg))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
