# -*- coding: utf-8 -*-
"""figcodec.py — 中間の形 (翻訳の道具の IR = Python の tuple の木) と、図 (bled-figure/1 = JSON) の間の、行きと帰り。
標準の library と check_figure.py (語彙の表) だけを使う。凍結した道具の code は import しない (帰りの道は、契約と図の file だけで動く)。

行き (enc_*): IR → 図。契約が持つ事 (式の文・列の名前・門の中身・状態 code・error code・文言・監査の種類・入力の欄の検査の中身) は、
              図に写さず、契約の key で指す。
帰り (dec_*): 契約 + 図 → IR。契約から引いて、元の IR の形に戻す。
"""
from __future__ import annotations

import re

from bled.flow import roleguard as RG
from bled.flow.check_figure import BUILTINS, COLTYPES, EXC, ISINST

BI_NAME = {v: k for k, v in BUILTINS.items()}
IS_NAME = {v: k for k, v in ISINST.items()}
CT_NAME = {v: k for k, v in COLTYPES.items()}
EXC_NAME = {v: k for k, v in EXC.items()}
QKIND = {0: "str", 1: "int", 2: "float", 3: "bool"}                      # query・path の欄の型 (道具の kind)
BKIND = {0: "any", 1: "str", 2: "int", 3: "float", 4: "bool", 5: "list", 6: "object"}   # 本文の欄の型 (道具の kind)
QKIND_R = {v: k for k, v in QKIND.items()}
BKIND_R = {v: k for k, v in BKIND.items()}
AUDIT_ARGS = ["category", "action", "status", "target_type", "target_id", "metadata", "request_id", "ip"]


class CodecError(Exception):
    pass


# ───────────────────────── 行き: IR → 図 ─────────────────────────
class Enc:
    """1 操作ぶんの行き。lost = 中間の形に在って、図に要らなかった物 (種類ごとの数)。moved = 契約へ移した物 (種類ごとの数)。"""

    def __init__(self, gate_keys, audit_key_of):
        self.gate_keys = gate_keys            # IR の門の番号 → 契約の門の key
        self.audit_key_of = audit_key_of      # (category, action) → 契約の監査の式の key
        self.lost = {}
        self.moved = {}
        self.term = {}                        # 仮の枝の名前 → {op, status, code, text, n, seq, in}
        self.seq = 0
        self.fields = {}                      # 入力の欄 (ref → 道具が読んだ検査の中身)
        self.field_order = []
        self.body_required = None
        self.in_kinds = []
        self.rows_cols = {}                   # 式 → 列の名前 (IR の spec から)

    def note(self, d, k, n=1):
        d[k] = d.get(k, 0) + n

    def ph(self, op, **kw):
        self.seq += 1
        name = "zz%d" % self.seq
        self.term[name] = dict(op=op, seq=self.seq, **kw)
        return name

    # ---- 式 ----
    def e(self, x):
        k = x[0]
        if k == "c":
            return ["c", x[1]]
        if k == "l":
            return ["l", x[1]]
        if k == "ctxv":
            return ["ctx"]
        if k == "ga":
            return ["ga", self.e(x[1]), x[2]]
        if k == "gad":
            return ["gad", self.e(x[1]), x[2], self.e(x[3])]
        if k == "gi":
            return ["gi", self.e(x[1]), self.e(x[2])]
        if k == "sl":
            return ["sl", self.e(x[1]), self.e(x[2]), self.e(x[3])]
        if k == "bin":
            return ["bin", x[1], self.e(x[2]), self.e(x[3])]
        if k in ("neg", "not", "first", "one", "col0"):
            return [k, self.e(x[1])]
        if k == "fn_str":
            return ["str", self.e(x[1])]
        if k == "cmp":
            return ["cmp", x[1], self.e(x[2]), self.e(x[3])]
        if k == "isinst":
            return ["isinst", self.e(x[1]), IS_NAME[x[2]]]
        if k in ("and", "or"):
            return [k, [self.e(y) for y in x[1]]]
        if k == "ife":
            return ["ife", self.e(x[1]), self.e(x[2]), self.e(x[3])]
        if k == "fstr":
            return ["fstr", [p[1] if p[0] == "c" else ["fmt", self.e(p[1]), p[2]] for p in x[1]]]
        if k == "list":
            return ["list", [self.e(y) for y in x[1]]]
        if k == "dict":
            return ["dict", [[self.e(a), self.e(b)] for a, b in x[1]]]
        if k == "builtin":
            return ["builtin", BI_NAME[x[1]], [self.e(y) for y in x[2]]]
        if k == "range":
            return ["range", [self.e(y) for y in x[1]]]
        if k == "meth":
            return ["meth", x[1], self.e(x[2]), [self.e(y) for y in x[3]]]
        if k == "callfn":
            return ["callfn", x[1], [self.e(y) for y in x[2]]]
        if k == "lcopt":
            return ["opt", x[1], self.e(x[2]), self.e(x[3])]
        if k == "expr_value":
            self.note(self.lost, "式を包むだけの印 (expr_value)")
            return self.e(x[1])
        if k == "commit":
            return ["commit"]
        if k == "lc":
            _, kind, elt, gens = x
            el = [self.e(elt[0]), self.e(elt[1])] if kind == "dict" else self.e(elt)
            return ["lc", kind, el, [[self.target(tg), self.e(it), [self.e(c) for c in ifs]] for tg, it, ifs in gens]]
        if k == "rowsq":
            _, key, args, spec, model = x
            names = [n for n, _t in spec]
            if self.rows_cols.setdefault(key, names) != names:
                raise CodecError("式 %s の列の名前が、呼ぶ所ごとに違う" % key)
            self.note(self.moved, "式の列の名前 (契約の cols)", len(names))
            if model is not None:
                self.note(self.lost, "行の持ち主の model の名前 (rowsq の 5 番目。訳す時だけ使う)")
            return ["rows", key, [self.e(y) for y in args], [CT_NAME[t] for _n, t in spec]]
        if k == "dbwrite":
            return ["write", x[1], [self.e(y) for y in x[2]]]
        if k == "audit":
            a = x[1]
            if not (a[0][0] == "c" and a[1][0] == "c" and isinstance(a[0][1], str) and isinstance(a[1][1], str)):
                raise CodecError("監査の種類 (category・action) が定数でない: 契約の式に固定できない")
            self.note(self.moved, "監査の種類 (category・action → 契約の audits)", 2)
            return ["audit", self.audit_key_of[(a[0][1], a[1][1])], [self.e(y) for y in a[2:]]]
        raise CodecError("図に落とせない式の種類 %r" % (k,))

    def target(self, tg):
        if len(tg) != 1:
            raise CodecError("受ける名前の形 (要素が 1 つでない)")
        return self.tnode(tg[0])

    def tnode(self, t):
        if t[0] == "n":
            return t[1]
        if t[0] == "t":
            return [self.tnode(y) for y in t[1]]
        raise CodecError("受ける名前の形")

    def msg(self, m, tinfo):
        """fail の文言: 定数の文 (か f-string) を 1 つだけ、契約の文言へ移し、図には ["text"] を置く。"""
        if m[0] == "c" and isinstance(m[1], str) and "text" not in tinfo:
            tinfo["text"], tinfo["n"] = m[1], 0
            self.note(self.moved, "文言 (契約の texts)")
            return ["text"]
        if m[0] == "fstr" and "text" not in tinfo:
            tpl, args, ok = "", [], True
            for p in m[1]:
                if p[0] == "c":
                    if "{" in p[1] or "}" in p[1] or p[1] == "":
                        ok = False
                    tpl += p[1]
                else:
                    if p[2] is not None:
                        ok = False
                    tpl += "{%d}" % len(args)
                    args.append(p[1])
            if ok and 1 <= len(args) <= 9:
                tinfo["text"], tinfo["n"] = tpl, len(args)
                self.note(self.moved, "文言 (契約の texts)")
                return ["text", [self.e(a) for a in args]]
            return self.e(m)
        if m[0] == "or":
            return ["or", [self.msg(y, tinfo) for y in m[1]]]
        if m[0] == "fn_str":
            return ["str", self.msg(m[1], tinfo)]
        return self.e(m)

    # ---- 段 ----
    def block(self, stmts, main):
        return [self.s(x, main) for x in stmts]

    def s(self, st, main):
        k = st[0]
        if k == "set":
            return {"op": "set", "to": st[1], "v": self.e(st[2])}
        if k == "setitem":
            return {"op": "setitem", "on": self.e(st[1]), "key": self.e(st[2]), "v": self.e(st[3])}
        if k == "expr":
            return {"op": "do", "v": self.e(st[1])}
        if k == "commit":
            return {"op": "commit"}
        if k == "if":
            return {"op": "if", "cond": self.e(st[1]), "then": self.block(st[2], main), "else": self.block(st[3], main)}
        if k == "for":
            return {"op": "for", "to": self.target(st[1]), "in": self.e(st[2]), "do": self.block(st[3], main)}
        if k == "while":
            return {"op": "while", "cond": self.e(st[1]), "do": self.block(st[2], main)}
        if k == "brk":
            return {"op": "break"}
        if k == "cont":
            return {"op": "continue"}
        if k == "ret":
            if main:
                return {"op": "end", "branch": self.ph("end"), "v": self.e(st[1])}
            return {"op": "return", "v": self.e(st[1])}
        if k == "unsupp":
            return {"op": "todo", "branch": self.ph("todo"), "why": st[1], "note": st[2]}
        if k == "apperr":
            _, status, code, msg, det = st
            ti = {}
            m = self.msg(msg, ti)
            self.note(self.moved, "状態 code と error code (契約の枝)", 2)
            return {"op": "fail", "branch": self.ph("fail", status=status, code=code, text=ti.get("text"), n=ti.get("n"), plain=self.e(msg)), "msg": m, "det": self.e(det)}
        if k == "raise_type":
            return {"op": "raise", "type": EXC_NAME[st[1]], "branch": self.ph("raise")}
        if k == "reraise":
            return {"op": "reraise"}
        if k == "try":
            _, body, handlers, orelse = st
            return {"op": "try", "do": self.block(body, main),
                    "catch": [{"types": [EXC_NAME[t] for t in types], "as": nm, "do": self.block(hb, main)} for types, nm, hb in handlers],
                    "else": self.block(orelse, main)}
        if k == "gate":
            self.note(self.moved, "門の中身 (種類・役割・階層 → 契約の gates) と、断る時の文言")
            return {"op": "gate", "gate": self.gate_keys[st[1]]}
        if k == "pparam":
            _, local, idx, name, kind, allowed = st
            ref = "path." + name
            self.fields[ref] = dict(src="pparam", idx=idx, type=QKIND[kind], required=True, nullable=False, enum=list(allowed) if allowed else None)
            self.field_order.append(ref)
            self.in_kinds.append("path")
            self.note(self.moved, "入力の欄の検査の中身 (型・必須・既定値・範囲・列挙 → 契約の input.fields)")
            return {"op": "in", "field": ref, "to": local}
        if k == "qparam":
            _, local, alias, kind, required, default, opts, allowed, islist = st
            ref = "query." + alias
            lo = opts.get("ge", opts.get("gt") + 1 if isinstance(opts.get("gt"), int) and kind == 1 else None)
            hi = opts.get("le", opts.get("lt") - 1 if isinstance(opts.get("lt"), int) and kind == 1 else None)
            if "gt" in opts or "lt" in opts:
                self.note(self.lost, "query の範囲の gt・lt (整数は ge・le に直して契約の min・max に置いた)")
            self.fields[ref] = dict(src="qparam", type=QKIND[kind], required=bool(required), nullable=False, default=default, min=lo, max=hi,
                                    min_len=opts.get("min_length"), max_len=opts.get("max_length"), enum=list(allowed) if allowed else None, islist=bool(islist))
            self.field_order.append(ref)
            self.in_kinds.append("query")
            self.note(self.moved, "入力の欄の検査の中身 (型・必須・既定値・範囲・列挙 → 契約の input.fields)")
            return {"op": "in", "field": ref, "to": local}
        if k == "bodymodel":
            _, local, spec, required = st
            self.body_required = bool(required)
            self.in_kinds.append("body")
            names = None
            if spec is not None:
                names = []
                for nm, kind, nullable, req in spec["fields"]:
                    self.fields["body." + nm] = dict(src="body", type=BKIND[kind], required=bool(req), nullable=bool(nullable))
                    names.append(nm)
                self.note(self.moved, "入力の欄の検査の中身 (型・必須・既定値・範囲・列挙 → 契約の input.fields)", len(names))
                self.note(self.lost, "本文の検査の表の中の、既定値を埋める手続きの名前 (norm の段が同じ名前を持つ)")
            return {"op": "body", "to": local, "fields": names}
        if k == "bodynorm":
            return {"op": "norm", "local": st[1], "proc": st[2]}
        if k == "verr":
            kinds = []
            for x in self.in_kinds:
                if x not in kinds:
                    kinds.append(x)
            return {"op": "check", "branches": [self.ph("check", **{"in": x}) for x in kinds]}
        raise CodecError("図に落とせない段の種類 %r" % (k,))


# ───────────────────────── 帰り: 契約 + 図 → IR ─────────────────────────
class Dec:
    def __init__(self, contract, figure, common):
        self.c, self.f, self.common = contract, figure, common
        self.exprs = {e["key"]: e for e in contract["exprs"]}
        self.branches = {b["key"]: b for b in contract["branches"]}
        self.gates = {g["key"]: g for g in contract["gates"]}
        self.fields = {"%s.%s" % (x["in"], x["name"]): x for x in contract["input"]["fields"]}
        self.gate_index = {}
        self.authz = None
        self.path_names = re.findall(r"\{([^}:]+)(?::[^}]*)?\}", contract["trigger"]["path"])

    def text_of(self, bk):
        t = self.branches[bk]["text"]
        d = self.common["texts"][t[2:]] if t.startswith("c.") else self.c["texts"][t]
        return d["s"]

    def e(self, x, bk=None):
        k = x[0]
        if k == "c":
            return ("c", x[1])
        if k == "l":
            return ("l", x[1])
        if k == "ctx":
            return ("ctxv",)
        if k == "text":
            s = self.text_of(bk)
            if len(x) == 1:
                return ("c", s)
            args = [self.e(a) for a in x[1]]
            parts, pos = [], 0
            for m in re.finditer(r"\{(\d)\}", s):
                if m.start() > pos:
                    parts.append(("c", s[pos:m.start()]))
                parts.append(("fmt", args[int(m.group(1))], None))
                pos = m.end()
            if pos < len(s):
                parts.append(("c", s[pos:]))
            return ("fstr", parts)
        if k == "ga":
            return ("ga", self.e(x[1]), x[2])
        if k == "gad":
            return ("gad", self.e(x[1]), x[2], self.e(x[3]))
        if k == "gi":
            return ("gi", self.e(x[1]), self.e(x[2]))
        if k == "sl":
            return ("sl", self.e(x[1]), self.e(x[2]), self.e(x[3]))
        if k == "bin":
            return ("bin", x[1], self.e(x[2]), self.e(x[3]))
        if k in ("neg", "not", "first", "one", "col0"):
            return (k, self.e(x[1], bk) if k == "not" else self.e(x[1]))
        if k == "str":
            return ("fn_str", self.e(x[1], bk))
        if k == "role":
            # 役の調べ ["role", R] の意味 = 「券の役の一覧に R が在る」。読み手 (道ごとの突き合わせ) には、この意味の形で渡す (出し手も、この意味の命令を出す)
            return ("cmp", "in", self.e(["c", x[1]]), ("ga", self.e(["ctx"]), "roles"))
        if k == "cmp":
            return ("cmp", x[1], self.e(x[2]), self.e(x[3]))
        if k == "isinst":
            return ("isinst", self.e(x[1]), ISINST[x[2]])
        if k in ("and", "or"):
            return (k, [self.e(y, bk) for y in x[1]])
        if k == "ife":
            return ("ife", self.e(x[1]), self.e(x[2]), self.e(x[3]))
        if k == "fstr":
            return ("fstr", [("c", p) if isinstance(p, str) else ("fmt", self.e(p[1]), p[2]) for p in x[1]])
        if k == "list":
            return ("list", [self.e(y) for y in x[1]])
        if k == "dict":
            return ("dict", [(self.e(a), self.e(b)) for a, b in x[1]])
        if k == "builtin":
            return ("builtin", BUILTINS[x[1]], [self.e(y) for y in x[2]])
        if k == "range":
            return ("range", [self.e(y) for y in x[1]])
        if k == "meth":
            return ("meth", x[1], self.e(x[2]), [self.e(y) for y in x[3]])
        if k == "callfn":
            return ("callfn", x[1], [self.e(y) for y in x[2]])
        if k == "opt":
            return ("lcopt", x[1], self.e(x[2]), self.e(x[3]))
        if k == "commit":
            return ("commit",)
        if k == "lc":
            _, kind, el, gens = x
            elt = (self.e(el[0]), self.e(el[1])) if kind == "dict" else self.e(el)
            return ("lc", kind, elt, [(self.target(tg), self.e(it), [self.e(c) for c in ifs]) for tg, it, ifs in gens])
        if k == "rows":
            _, key, args, types = x
            cols = self.exprs[key]["cols"]
            if len(cols) != len(types):
                raise CodecError("式 %s の列の数が、契約と図で違う" % key)
            return ("rowsq", key, [self.e(y) for y in args], [(n, COLTYPES[t]) for n, t in zip(cols, types)], None)
        if k in ("write", "outbox", "enqueue"):
            key = x[1]
            if k == "outbox":
                key = next(g["expr"] for g in self.c["egress"] if g["key"] == x[1])
            if k == "enqueue":
                key = next(q["expr"] for q in self.c["enqueues"] if q["job"] == x[1])
            return ("dbwrite", key, [self.e(y) for y in x[2]])
        if k == "audit":
            ex = self.exprs[x[1]]
            ad = self.c["audits"][ex["audit_emit"][0]]
            return ("audit", [("c", ad["category"]), ("c", ad["action"])] + [self.e(y) for y in x[2]])
        raise CodecError("知らない式の種類 %r" % (k,))

    def target(self, t):
        return [self.tnode(t)]

    def tnode(self, t):
        if isinstance(t, str):
            return ("n", t)
        return ("t", [self.tnode(y) for y in t])

    def block(self, steps):
        out = []
        for s in steps:
            out.extend(self.s(s))
        return out

    def s(self, s):
        """段 1 つ。roles を持つ式を呼ぶ段の手前には、出し手が契約から出す役の確かめが在る (bled.flow.roleguard)。同じ関数から、同じ確かめを、ここに置く。"""
        out = []
        for _key, roles in RG.guards(self.c, s):
            status, code, msg = RG.deny(self.common, roles)
            deny = [("apperr", status, code, ("c", msg), ("c", None))]
            node = deny
            for r in reversed(roles):
                node = [("if", self.e(["role", r]), [], node)]
            out.append(("if", ("isinst", self.e(["ga", ["ctx"], "roles"]), RG.list_tag()), node, deny))      # 券の roles が list でなければ、どの役も「無い」
        return out + self._s(s)

    def _s(self, s):
        op = s["op"]
        if op == "authz":
            self.authz = s
            self.gate_index = {gk: i for i, gk in enumerate(s["gates"])}
            return []          # 口の出し手が、門が在る時に、頭で必ず呼ぶ (IR の段としては無い)
        if op == "gate":
            return [("gate", self.gate_index[s["gate"]])]
        if op == "in":
            ref = s["field"]
            fld = self.fields[ref]
            enum = tuple(fld["enum"]) if fld.get("enum") else None
            if fld["in"] == "path":
                return [("pparam", s["to"], self.path_names.index(fld["name"]), fld["name"], QKIND_R[fld["type"]], enum)]
            opts = {}
            for a, b in (("min", "ge"), ("max", "le"), ("min_len", "min_length"), ("max_len", "max_length")):
                if a in fld:
                    opts[b] = int(fld[a]) if float(fld[a]).is_integer() else fld[a]
            typ = fld["type"]
            if fld["in"] == "header":
                return [("hparam", s["to"], fld["name"], QKIND_R[typ], fld["required"], fld.get("default"), opts, enum)]
            return [("qparam", s["to"], fld["name"], QKIND_R[typ], fld["required"], fld.get("default"), opts, enum, False)]
        if op == "body":
            spec = None
            if s["fields"] is not None:
                spec = {"fields": [(nm, BKIND_R[self.fields["body." + nm]["type"]], self.fields["body." + nm]["nullable"], self.fields["body." + nm]["required"]) for nm in s["fields"]]}
            return [("bodymodel", s["to"], spec, self.c["input"]["body"]["required"])]
        if op == "check":
            return [("verr",)]
        if op == "norm":
            return [("bodynorm", s["local"], s["proc"])]
        if op == "set":
            return [("set", s["to"], self.e(s["v"]))]
        if op == "setitem":
            return [("setitem", self.e(s["on"]), self.e(s["key"]), self.e(s["v"]))]
        if op == "do":
            return [("expr", self.e(s["v"]))]
        if op == "commit":
            return [("commit",)]
        if op == "if":
            return [("if", self.e(s["cond"]), self.block(s["then"]), self.block(s["else"]))]
        if op == "for":
            return [("for", self.target(s["to"]), self.e(s["in"]), self.block(s["do"]))]
        if op == "while":
            return [("while", self.e(s["cond"]), self.block(s["do"]))]
        if op == "break":
            return [("brk",)]
        if op == "continue":
            return [("cont",)]
        if op == "return":
            return [("ret", self.e(s.get("v", ["c", None])))]
        if op == "end":
            return [("ret", self.e(s["v"]))] if "v" in s else []
        if op == "fail" and "branch" not in s:
            return [("apperr", s["status"], s["code"], self.e(s["msg"]), self.e(s["det"]))]
        if op == "fail":
            b = self.branches[s["branch"]]
            return [("apperr", b["status"], b["code"], self.e(s["msg"], s["branch"]), self.e(s["det"]))]
        if op == "raise":
            return [("raise_type", EXC[s["type"]])]
        if op == "reraise":
            return [("reraise",)]
        if op == "todo":
            return [("unsupp", s["why"], s.get("note", ""))]
        if op == "try":
            return [("try", self.block(s["do"]), [([EXC[t] for t in h["types"]], h["as"], self.block(h["do"])) for h in s["catch"]], self.block(s["else"]))]
        raise CodecError("知らない段 %r" % (op,))

    def gate_tuple(self, gk):
        """契約の門 → 口の出し手が読む形 ((種類, 引数…), 人の操作の印)。"""
        g = self.gates[gk]
        if g["kind"] == "panel":
            return (("role", tuple(sorted(g["roles"])), "panel"), 0)
        if g["kind"] == "role":
            return (("role", tuple(sorted(g["roles"]))), 1)
        if g["kind"] == "admin_tier":
            return (("tier", g["min"], False), 1)
        if g["kind"] == "lv":
            return (("lv", g["min"]), 1)
        raise CodecError("口の出し手が知らない門の種類 %s" % g["kind"])
