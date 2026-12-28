# -*- coding: utf-8 -*-
"""lift_fig.py — 契約と図 (2 個で 1 つ) を、記号のまま流して、「道」の集合にする。

図 → 中間の形は、図の codec (`..\\figcodec.py` の Dec。図の欄を 1 対 1 に写すだけの物)。その先は、ここに書いた解釈器。
**口の出し手 (emit_blex.py) は使わない。** 契約から引く物: 式の key と列・拒否の状態 code と error code と文言・門の断り方・入力の欄の範囲・監査の種類。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from bled.flow import figcodec  # noqa: E402
from bled.conform.aterm import NotModeled, Obj, const, enumerate_paths, freeze  # noqa: E402

CMPMAP = {"==": "==", "!=": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">=", "is": "==", "isnot": "!="}


class Raised(Exception):
    """code = 例外の種類の番号。"sym" = 共有の部品の中で起きた例外 (種類 symtype は、受ける側の比べで決まる)。"""

    def __init__(self, code, val, symtype=None):
        self.code, self.val, self.symtype = code, val, symtype


class Ret(Exception):
    def __init__(self, val):
        self.val = val


class Brk(Exception):
    pass


class Cont(Exception):
    pass


class Pair:
    """契約と図の対 1 つ。"""

    def __init__(self, contract, figure, common):
        self.c, self.f, self.common = contract, figure, common
        self.dec = figcodec.Dec(contract, figure, common)
        self.main = self.dec.block(figure["main"]["steps"])
        self.procs = {p["name"]: (list(p["params"]), self.dec.block(p["steps"])) for p in figure["procs"]}
        self.fields = {"%s.%s" % (x["in"], x["name"]): x for x in contract["input"]["fields"]}
        oks = sorted({b["status"] for b in contract["branches"] if b["by"] == "ok" and "status" in b})
        self.status = oks[0] if oks and oks[0] != 200 else None
        self._sum = {}

    def outcomes(self, name):
        if name not in self._sum:
            self._sum[name] = None
            self._sum[name] = sorted({end[1] for _d, _a, end in self.paths(name) if end[0] == "exc"}, key=str)
        if self._sum[name] is None:
            raise NotModeled("手続きの再帰")
        return self._sum[name]

    def paths(self, name=None, budget=4000):
        return enumerate_paths(lambda d: FRun(self, name, d).go(), budget)

    def gate_deny(self, i):
        """門 i が断る時の (err か err0, 状態 code, error code, 文言の A)。契約の門と、共通の表 (門の種類ごとの断り方・文言) から。"""
        g = self.dec.gates[self.dec.authz["gates"][i]]
        gk = self.common["gate_kinds"][g["kind"]]
        if not gk.get("deny"):
            raise NotModeled("門の種類 %s の断り方が、共通の表に無い" % g["kind"])
        dn = gk["deny"][0]
        tmpl = self.common["texts"][dn["text"][2:]]["s"]
        if g["kind"] in ("panel", "role"):
            msg = ("c", tmpl.replace("{0}", "[" + ", ".join(repr(x) for x in sorted(g["roles"])) + "]"))
        elif g["kind"] == "admin_tier":
            msg = ("c", tmpl.replace("{0}", str(g["min"])))
        elif g["kind"] == "lv":
            head, _sep, tail = tmpl.replace("{0}", str(g["min"])).partition("{1}")
            parts = [("c", head), ("str", ("ga", ("ctx",), "clearance_lv"))] + ([("c", tail)] if tail else [])
            msg = ("fstr", tuple(parts))
        else:
            raise NotModeled("門の種類 %s の段" % g["kind"])
        return ("err0" if g["kind"] == "panel" else "err"), dn["status"], dn["code"], msg


class FRun:
    def __init__(self, pair, name, decider):
        self.p, self.name, self.d = pair, name, decider
        self.atoms = []
        self.env = {}
        self.catch = []
        self.ntmp = 0
        self.tryflags = []            # try の中に居る間の印 (その try で、もう「最初の区切り」を過ぎたか)

    def atom(self, *a):
        self.atoms.append(freeze(a))

    def go(self):
        p = self.p
        if self.name is None:
            body, status = p.main, p.status
        else:
            params, body = p.procs[self.name]
            for i, nm in enumerate(params):
                self.env[nm] = ("param", i)
            status = None
        try:
            if self.name is None and p.dec.authz is not None and p.dec.authz.get("gates"):
                self.atom("call", "run", p.dec.authz["expr"], ("list", ()), ())
            self.block(body)
        except Ret as r:
            return tuple(self.atoms), ("ret", freeze(r.val), status)
        except Raised as r:
            return tuple(self.atoms), ("exc", (r.symtype or "implicit") if r.code == "sym" else r.code)
        except (Brk, Cont):
            raise NotModeled("繰り返しの外の break / continue")
        return tuple(self.atoms), ("ret", ("c", None), status)

    def chkpoint(self):
        """文の区切り。try の中では、区切りごとに、「共有の部品の中で起きた例外が、ここで表に出る」道を 1 本足す。"""
        if self.tryflags:
            if self.d.choose(2) == 1:
                self.atoms.append(("implicit",))
                raise Raised("sym", ("implicit",))

    # ---- 条件 ----
    def decide(self, r):
        if r[0] == "k":
            return r[1] != 0
        c = self.d.choose(2)
        self.atom("if", r[1], c == 0)
        return (c == 0) != r[2]

    def t(self, ir):
        k = ir[0]
        if k == "cmp":
            op, a, b = ir[1], ir[2], ir[3]
            if op in ("is", "isnot") and tuple(b) == ("c", None):
                return ("r", ("isnone", self.e(a)), op == "isnot")
            if op in ("is", "isnot") and tuple(a) == ("c", None):
                return ("r", ("isnone", self.e(b)), op == "isnot")
            if op in CMPMAP:
                x = self.e(a)
                y = self.e(b)
                return ("r", ("cmp", CMPMAP[op], x, y), False)
            if op in ("in", "notin"):
                x = self.e(a)
                y = self.e(b)
                return ("r", ("cmp", "in", x, y), op == "notin")
            raise NotModeled("比べ %s" % op)
        if k == "not":
            r = self.t(ir[1])
            if r[0] == "k":
                return ("k", 0 if r[1] else 1)
            return ("r", r[1], not r[2])
        if k in ("and", "or"):
            items = ir[1]
            r = self.t(items[0])
            for y in items[1:]:
                truth = self.decide(r)
                if k == "and":
                    r = self.t(y) if truth else ("k", 0)
                else:
                    r = ("k", 1) if truth else self.t(y)
            return r
        if k == "isinst":
            return ("r", ("isinst", self.e(ir[1]), ir[2]), False)
        if k == "list_in":
            return ("r", ("list_in", self.e(ir[1]), self.e(ir[2])), False)
        if k == "c":
            return ("k", 1 if ir[1] else 0)
        return ("r", ("truthy", self.e(ir)), False)

    # ---- 値 ----
    def lst(self, items):
        o = Obj("list")
        for it in items:
            o.items.append(self.e(it))
        return o

    def call_atom(self, use, key, args, cols=()):
        aa = freeze(args)
        self.atom("call", use, key, aa, tuple(cols))
        return aa

    def e(self, ir):
        k = ir[0]
        if k == "c":
            return const(ir[1])
        if k == "l":
            return self.env.get(ir[1], ("c", None))
        if k == "ctxv":
            return ("ctx",)
        if k == "ga":
            return ("ga", self.e(ir[1]), ir[2])
        if k == "gad":
            x = self.e(ir[1])
            return ("gad", x, ir[2], self.e(ir[3]))
        if k == "gi":
            x = self.e(ir[1])
            return ("gi", x, self.e(ir[2]))
        if k == "sl":
            x = self.e(ir[1])
            a = self.e(ir[2])
            return ("sl", x, a, self.e(ir[3]))
        if k == "bin":
            x = self.e(ir[2])
            return ("bin", ir[1], x, self.e(ir[3]))
        if k == "neg":
            return ("neg", self.e(ir[1]))
        if k in ("not", "cmp", "isinst", "list_in"):
            r = self.t(ir)
            return ("c", r[1] != 0) if r[0] == "k" else ("bool", r[1], r[2])
        if k == "and":
            items = ir[1]
            v = self.e(items[0])
            for y in items[1:]:
                if not self.decide(("r", ("truthy", v), False)):
                    return v
                v = self.e(y)
            return v
        if k == "or":
            items = ir[1]
            v = self.e(items[0])
            for y in items[1:]:
                if self.decide(("r", ("truthy", v), False)):
                    return v
                v = self.e(y)
            return v
        if k == "ife":
            return self.e(ir[2]) if self.decide(self.t(ir[1])) else self.e(ir[3])
        if k == "fstr":
            parts = []
            for q in ir[1]:
                if q[0] == "c":
                    parts.append(("c", q[1]))
                else:
                    x = self.e(q[1])
                    parts.append(("fmt", x, q[2]) if q[2] else ("str", x))
            return ("fstr", freeze(tuple(parts)))
        if k == "fn_str":
            return ("str", self.e(ir[1]))
        if k == "list":
            return self.lst(ir[1])
        if k == "dict":
            o = Obj("dict")
            for kk, vv in ir[1]:
                if kk[0] == "c" and not isinstance(kk[1], str) and (kk[1] is None or isinstance(kk[1], (bool, int))):
                    # 文字列でない定数の key (null・真偽・整数) は、応答の JSON の key の文字列に成る: null → "null"・true → "true"・5 → "5" (出し手は、出す時にこの文字列に直して置く)
                    kk = ("c", "null" if kk[1] is None else ("true" if kk[1] is True else ("false" if kk[1] is False else str(kk[1]))))
                key = self.e(kk) if (kk[0] == "c" and isinstance(kk[1], str)) else ("str", self.e(kk))
                o.items.append((key, self.e(vv)))
            return o
        if k == "builtin":
            return ("builtin", ir[1], self.lst(ir[2]))
        if k == "range":
            return ("range",) + tuple(self.e(x) for x in ir[1])
        if k == "meth":
            o = self.e(ir[2])
            al = self.lst(ir[3])
            self.atom("meth", ir[1], o, al)
            return ("methres", ir[1], freeze(o), freeze(al))
        if k == "callfn":
            name = ir[1]
            if name not in self.p.procs:
                raise NotModeled("図に無い手続き %s を呼ぶ" % name)
            aa = tuple(freeze(self.e(a)) for a in ir[2])
            self.atom("pcall", name, aa)
            outs = self.p.outcomes(name)
            c = self.d.choose(1 + len(outs)) if outs else 0
            if c:
                raise Raised(outs[c - 1] if isinstance(outs[c - 1], int) else "sym", ("raised",))
            return ("pcallres", name, aa)
        if k == "rowsq":
            _, key, args, spec, _model = ir
            aa = self.call_atom("rows", key, self.lst(args), [(n, tc) for n, tc in spec])
            return ("rows", key, aa)
        if k == "lcopt":
            _, tname, val, conv = ir
            v = self.e(val)
            self.env[tname] = v
            if self.decide(("r", ("isnone", v), False)):
                return ("c", None)
            return self.e(conv)
        if k == "expr_value":
            return self.e(ir[1])
        if k == "audit":
            key = self.audit_key()
            self.call_atom("exec", key, self.lst(list(ir[1]) + [("rid",), ("ip",)]))
            return ("c", None)
        if k == "rid":
            return ("rid",)
        if k == "ip":
            return ("ip",)
        if k == "dbwrite":
            _, key, args = ir
            o = Obj("dict")
            aa = self.call_atom("exec", key, self.lst(args))
            o.items.append((("c", "rowcount"), ("int", ("exec", key, aa))))
            return o
        if k in ("first", "one", "col0"):
            return (k, self.e(ir[1]))
        if k == "commit":
            return ("c", None)
        if k == "lc":
            return self.lc(ir)
        raise NotModeled("図の式の種類 %s" % k)

    def audit_key(self):
        ks = [e["key"] for e in self.p.c["exprs"] if e["rw"] == "a"]
        if len(ks) != 1:
            raise NotModeled("監査の式が %d 個の契約 (図の式 audit が、どの式かを名指しする形が要る)" % len(ks))
        return ks[0]

    def assign(self, tg, val):
        t = tg[0]
        if t[0] == "n":
            self.env[t[1]] = val
            return
        for i, sub in enumerate(t[1]):
            self.assign([sub], ("gi", val, ("c", i)))

    def loop_enter(self, it_ir):
        v = self.e(it_ir)
        ai = ("iter", freeze(v))
        c = self.d.choose(2)
        self.atom("loop", ai, c == 0)
        return ai, c == 0

    def lc(self, ir):
        _, kind, elt, gens = ir
        res = Obj("dict" if kind == "dict" else "list")

        def final():
            if kind == "dict":
                kk = self.e(elt[0]) if (elt[0][0] == "c" and isinstance(elt[0][1], str)) else ("str", self.e(elt[0]))
                res.items.append((kk, self.e(elt[1])))
            else:
                res.items.append(self.e(elt))

        def gen(i):
            if i == len(gens):
                final()
                return
            tg, it, ifs = gens[i]
            ai, entered = self.loop_enter(it)
            if not entered:
                return
            self.assign(tg, ("elem", ai, 0))
            for x in ifs:
                if not self.decide(self.t(x)):
                    return
            gen(i + 1)
        gen(0)
        if kind == "set":
            o = Obj("list")
            o.items.append(res)
            return ("builtin", 8, o)
        return res

    # ---- 段 ----
    def block(self, stmts):
        for st in stmts:
            self.s(st)

    def s(self, st):
        k = st[0]
        if k == "set":
            self.env[st[1]] = self.e(st[2])
            self.chkpoint()
        elif k == "setitem":
            o = self.e(st[1])
            kk = self.e(st[2])
            self.atom("setitem", o, kk, self.e(st[3]))
            self.chkpoint()
        elif k == "expr":
            self.e(st[1])
            self.chkpoint()
        elif k == "if":
            self.block(st[2] if self.decide(self.t(st[1])) else st[3])
            self.chkpoint()
        elif k == "for":
            _, tg, it, body = st
            v = self.e(it)
            self.chkpoint()
            ai = ("iter", freeze(v))
            c = self.d.choose(2)
            self.atom("loop", ai, c == 0)
            if c == 0:
                self.assign(tg, ("elem", ai, 0))
                try:
                    self.block(body)
                except (Brk, Cont):
                    pass
            self.chkpoint()
        elif k == "while":
            raise NotModeled("while の繰り返し")
        elif k == "brk":
            raise Brk()
        elif k == "cont":
            raise Cont()
        elif k == "ret":
            v = self.e(st[1])
            if st[1][0] not in ("l", "c"):
                self.chkpoint()            # try の中の return の式 (変数・定数だけの物を除く) で起きた例外は、その try が受ける。口が、ここで例外の印を見ていなければ、合わない
            raise Ret(v)
        elif k == "unsupp":
            self.atom("raise", 9, ("c", None))
            raise Raised(9, ("c", None))
        elif k == "apperr":
            _, status, code, msg, det = st
            m = self.e(msg)
            dd = self.e(det)
            e = ("err", status, code, freeze(m), freeze(dd))
            self.atom(*e)
            raise Raised(1, ("apperr",) + e[1:])
        elif k == "raise_type":
            self.atom("raise", st[1], ("c", None))
            raise Raised(st[1], ("c", None))
        elif k == "reraise":
            if not self.catch:
                self.atom("raise", 8, ("c", None))
                raise Raised(8, ("c", None))
            code, val, symtype = self.catch[-1]
            self.atom("raise", (symtype or "implicit") if code == "sym" else code, val)
            raise Raised(code, val, symtype)
        elif k == "commit":
            pass
        elif k == "try":
            self.s_try(st)
        elif k == "gate":
            i = st[1]
            c = self.d.choose(2)
            self.atom("gate", i, c == 0)
            if c:
                kind, status, code, msg = self.p.gate_deny(i)
                e = (kind, status, code, freeze(msg), ("c", None))
                self.atom(*e)
                raise Raised(1, ("apperr",) + e[1:])
        elif k == "pparam":
            _, local, idx, name, kind, enum = st
            self.param(local, ("reqpath", idx), "path." + name, kind, 1, 0, None, enum)
        elif k == "hparam":
            _, local, name, kind, required, default, opts, allowed = st
            self.param(local, ("reqheader", name), "header." + name, kind, 1 if required else 0, 0, default, allowed)
        elif k == "qparam":
            _, local, alias, kind, required, default, opts, allowed, islist = st
            self.param(local, ("reqquery", alias), "query." + alias, kind, 1 if required else 0, 1 if islist else 0, default, allowed)
        elif k == "verr":
            self.atom("check")
            self.chkpoint()
        elif k == "bodymodel":
            self.bodymodel(st)
        elif k == "bodynorm":
            _, local, fname = st
            self.env[local] = self.e(("callfn", fname, [("l", local)]))
        else:
            raise NotModeled("図の段の種類 %s" % k)

    def param(self, local, raw, loc, kind, required, islist, default, allowed):
        fld = self.p.fields.get(loc, {})
        if fld.get("pattern") is not None:
            raise NotModeled("入力の欄の pattern の検査 (%s)" % loc)

        def cv(v):
            if isinstance(v, (list, tuple)):
                return ("list", tuple(const(x) for x in v))
            if isinstance(v, float) and v.is_integer() and kind == 1:
                v = int(v)
            return const(v)
        spec = (raw, loc, kind, required, islist, cv(default), cv(fld.get("min")), cv(fld.get("max")), cv(fld.get("min_len")), cv(fld.get("max_len")),
                cv(list(allowed)) if allowed else ("c", None))
        self.atom("param", *spec)
        self.env[local] = ("in", loc)

    def bodymodel(self, st):
        """本文の検査。欄の型・必須・null は bchk (共有の部品) が見る。範囲 (契約の入力の欄の min・max・長さ・列挙) は、欄ごとに、ここで起こす。"""
        _, local, spec, required = st
        req = 1 if required else 0
        self.atom("body", req)
        b = ("body", req)
        self.env[local] = b
        if spec is None:
            if not self.decide(("r", ("isnone", b), False)):
                if not self.decide(("r", ("isinst", b, 7), False)):
                    self.atom("verr", "body", "dict_type")
            return
        if not self.decide(("r", ("bodydict", b), False)):
            return
        for nm, kind, nullable, rq in spec["fields"]:
            self.atom("bchk", b, "body." + nm, nm, kind, 1 if nullable else 0, 1 if rq else 0)
            vf = self.field_paths(b, nm, kind)
            if vf is not None:
                self.atom("vfield", vf)

    def field_paths(self, b, nm, kind):
        """本文の欄 nm の範囲の検査の、全部の向き (契約の入力の欄から)。範囲の宣言が無ければ None。
        順: 欄が無い → null → 数の下限・上限 → 文字列 / 一覧の長さ → 列挙。最初の誤り 1 つで、その欄は終わる。"""
        fld = self.p.fields.get("body." + nm) or {}
        c = {k: fld[k] for k in ("min", "max", "min_len", "max_len", "pattern") if fld.get(k) is not None}
        enum = fld.get("enum")
        if not c and not enum:
            return None
        if "pattern" in c:
            raise NotModeled("入力の欄の pattern の検査 (body.%s)" % nm)
        loc = "body." + nm
        v = ("gad", b, nm, ("ptr", 0))
        num = [k for k in ("min", "max") if k in c]
        ln = [k for k in ("min_len", "max_len") if k in c]

        def numc(x):
            if isinstance(x, float) and x == int(x):
                x = int(x)
            return const(x)

        def run(d):
            atoms = []

            def dec(core):
                ch = d.choose(2)
                atoms.append(freeze(("if", core, ch == 0)))
                return ch == 0

            def body():
                if not dec(("nz", v)):
                    return
                if dec(("isnone", v)):
                    return
                if num:
                    isnum = dec(("isinst", v, 3))
                    if not isnum and kind == 3:
                        isnum = dec(("isinst", v, 4))
                    if isnum:
                        for k, op, typ in (("min", "<", "greater_than_equal"), ("max", ">", "less_than_equal")):
                            if k in c and dec(("cmp", op, v, numc(c[k]))):
                                atoms.append(("verr", loc, typ))
                                return
                if ln:
                    for tag, names in ((5, ("string_too_short", "string_too_long")), (6, ("too_short", "too_long"))):
                        if dec(("isinst", v, tag)):
                            if "min_len" in c and dec(("ltu", ("leni", v), c["min_len"])):
                                atoms.append(("verr", loc, names[0]))
                                return
                            if "max_len" in c and dec(("ltu", c["max_len"], ("leni", v))):
                                atoms.append(("verr", loc, names[1]))
                                return
                            return
                if enum:
                    if not dec(("cmp", "in", v, ("list", tuple(const(x) for x in enum)))):
                        atoms.append(("verr", loc, "literal_error"))
            body()
            return tuple(freeze(a) for a in atoms), ("stop",)
        paths = enumerate_paths(run, 600)
        return tuple(sorted({a for _d, a, _e in paths}, key=repr))

    def s_try(self, st):
        _, body, handlers, orelse = st
        self.tryflags.append([False])
        try:
            try:
                self.block(body)
            finally:
                self.tryflags.pop()
        except Raised as r:
            for types, nm, hb in handlers:
                if 0 in types:
                    hit = r.code not in (9, 0)
                elif r.code == "sym":
                    hit = False
                    for ty in types:                                # 受ける側の比べは、挙げた種類の全部を、順に見る
                        if ty in (0, 1, 9):
                            continue
                        if r.symtype is not None:
                            hit = hit or (r.symtype == ty)
                            continue
                        c = self.d.choose(2)
                        self.atoms.append(("excis", ty, c == 0))
                        if c == 0:
                            r.symtype = ty
                            hit = True
                else:
                    hit = r.code in types
                if not hit:
                    continue
                if nm:
                    self.env[nm] = r.val
                self.catch.append((r.code, r.val, r.symtype))
                try:
                    self.block(hb)
                finally:
                    self.catch.pop()
                return
            raise
        self.block(orelse)
