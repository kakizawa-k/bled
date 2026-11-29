# -*- coding: utf-8 -*-
"""emit.py -- 契約と流れ (図) から、口の binary (BLEX) を作る出し手。
対応する式: c・l・ctx・ga・gi・list・dict・rows・write・outbox・enqueue・audit・builtin (len だけ)。段: authz・gate (role)・in (path・query・header)・body (欄の型・必須・長さの範囲)・check・set・do・setitem・if (==・!=・<・>・<=・>=・not)・for・fail・end。
門は login と role。try・正規表現などは、まだ。
口の入口 (main) は、本物の形: begin → rv_init → rv_ctx_build → 経路の照合 (route・set_path) → 操作の pcall → out_ok → 終わる命令。
共有の部品 (lib) は、組んだ lib の名前の表 (手続きの番号) と data の長さ (口の data の始まりの番地) に合わせる。`LIB_NAMES` は、lib に残す根と署名の表 (bled.lib.build.check_names が突き合わせる)。
口の読み方 (conform/lift_bin.py) と 1 対 1 に合わせてある。同じ入力に、同じ出力 (乱数・時刻を使わない)。"""
from __future__ import annotations

import hashlib
import math
import re
import struct

from bled.blex import blex as B
from bled.flow import roleguard as RG
from bled.i18n import t as _t

# 共有の部品の名前と署名 (nin, nout)。順番が取り込みの番号。
LIB_NAMES = [
    ("begin", 3, 0), ("route", 4, 0), ("rv_init", 3, 0), ("rv_ctx_build", 0, 0), ("set_path", 3, 0), ("out_ok", 1, 0), ("out_exc", 0, 0),
    ("ctx_get", 0, 1), ("v_list", 0, 1), ("v_dict", 0, 1), ("v_push", 2, 0), ("v_dset", 3, 0),
    ("v_lit", 2, 1), ("v_int", 1, 1), ("v_getattr", 3, 1), ("x_rows", 4, 1), ("x_exec", 2, 1),
    ("rv_ridstr", 0, 1), ("rv_ipstr", 0, 1), ("req_query", 3, 1), ("param_conv", 1, 1), ("app_err", 5, 1),
    ("verr_flush", 0, 0), ("req_path", 1, 1), ("x_run", 2, 1), ("cell_true", 2, 1), ("v_eq", 2, 1), ("v_ne", 2, 1),
    ("body_pre", 1, 1), ("body_is_dict", 1, 1), ("bchk", 8, 0), ("v_getitem", 2, 1), ("req_header", 2, 1), ("v_truthy", 1, 1), ("v_setitem", 3, 0),
    ("v_getattr_d", 4, 1), ("v_is_none", 1, 1), ("v_isinstance", 2, 1), ("v_leni", 1, 1), ("verr_add", 4, 0), ("v_iter", 1, 1), ("v_list_len", 1, 1), ("v_list_get", 2, 1),
    ("v_lt", 2, 1), ("v_gt", 2, 1), ("v_le", 2, 1), ("v_ge", 2, 1), ("v_builtin", 2, 1), ("v_in", 2, 1),
    ("v_bool", 1, 1), ("v_add", 2, 1), ("v_neg", 1, 1), ("v_slice", 3, 1), ("v_str_of", 1, 1),
    ("v_concat", 1, 1), ("v_first", 1, 1), ("v_col0", 1, 1), ("v_flit", 2, 1),
]
# Method calls: one shared procedure per method, signature (receiver, list of arguments) -> value. Kept as roots so the built lib has them.
# (encode and isoformat are left out: the shared procedures return a str where Python gives bytes / raises AttributeError on a str)
METHOD_PROCS = ("get", "items", "append", "pop", "clear", "setdefault", "count", "endswith", "removesuffix", "replace", "lower", "split", "strip")
LIB_NAMES += [("m_" + m, 2, 1) for m in METHOD_PROCS]
# Builtins the shared procedure v_builtin computes with the meaning of Python (enumerate / zip / reversed stop there as not translated: not written)
# name -> (least, most) positional arguments Python takes (None = any). set is left out: the order of its items is not defined in Python
# (string hashing is randomized), so a value made from it has no single meaning yet.
BUILTIN_OK = {"len": (1, 1), "int": (0, 1), "float": (0, 1), "str": (0, 1), "bool": (0, 1), "list": (0, 1), "dict": (0, 1), "tuple": (0, 1),
              "sorted": (1, 1), "min": (1, None), "max": (1, None), "sum": (1, 2), "any": (1, 1), "all": (1, 1), "abs": (1, 1), "round": (1, 2), "repr": (1, 1)}
COND_KINDS = ("cmp", "not", "and", "or", "c", "isinst")      # condition forms written by Emitter.cond (a raw 0 / 1, the shape both path readers give a condition)
ISINST_CODE = {"none": 1, "bool": 2, "int": 3, "float": 4, "str": 5, "list": 6, "dict": 7, "set": 10}
CMP_CALL ={"==": "v_eq", "!=": "v_ne", "<": "v_lt", ">": "v_gt", "<=": "v_le", ">=": "v_ge", "in": "v_in"}     # if の比べ → 共有の部品 (読み手 lift_bin.CMPS と同じ対)。in = 「一覧に在る」(券の役の一覧に、役が在るか、に使う)
BUILTIN_LEN = 1                 # 組み込み len の番号 (bled.flow.check_figure.BUILTINS["len"] と同じ。出し手が出せる組み込みは、長さだけ)
_LIB = []


def real_lib():
    """組んだ共有の部品 (lib) = (binary, 名前の表 [[名前, nin, nout]] (手続きの番号の順), libdata (lib の data の長さ), 式の行 [(番号, 引数の数)])。
    口が呼ぶ手続きの番号と、口の data の始まりの番地は、この lib のもの (source から組む。1 回だけ)。"""
    if not _LIB:
        from bled.lib import bledlib, build as LB
        binary, names = LB.build()
        dlen = struct.unpack_from("<I", binary, 20)[0]
        _LIB.append((binary, names, (dlen + 3) & ~3, sorted(bledlib.build_lib().stmts)))
    return _LIB[0]
BKIND = {"any": 0, "str": 1, "int": 2, "float": 3, "bool": 4, "list": 5, "object": 6}
QKIND = {"str": 0, "int": 1, "float": 2, "bool": 3}
COLTYPES = {"text": 0, "int": 1, "float": 2, "num": 3, "bool": 4, "ts": 5, "date": 6, "json": 9}
RESERVED = 256                  # data の先頭の、共有の部品の作業の場所 (VS)。番地 = lib の data の長さ (L)
REGION_MAX = 0x20000            # 領域の上限
DATA_MAX = 16384                # 口の data の上限
OUT_SIZES = (0x8000, 0x4000)    # 応答の buffer の大きさの候補 (領域に入らなければ小さい方)
HEAP_WANT, HEAP_MIN = 0x14000, 0x4000
SRC_BIND = True                 # 口の data の終わりに、元 (契約・流れ・式の番号) の指紋 32 byte を置く。偽 = 置かない (試験用: 置かない版では、binary に出ない葉の書き換えが、出し直しの一致を通る)
NOTE_KEYS = ("note", "why")     # 注記の欄 (人が読む説明の文だけ)。指紋に入れない。bled.conform.reemit.NOTE_KEYS と同じ物 (reemit が、読み込みの時に突き合わせる)


def _plain(x):
    """注記の欄を除いた、普通の dict / list の写し (読みを記録する入れ物の上でも、読みに数えない読み方で写す)。"""
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in dict.items(x) if k not in NOTE_KEYS}
    if isinstance(x, list):
        return [_plain(v) for v in list.__iter__(x)]
    return x


def src_digest(contract, figure, exprno, lib_names=None):
    """元の指紋: 契約・流れ・式の番号の、注記を除いた全部の葉と構造 (key の順と空白には依らない) と、共有の部品の名前の表 (手続きの番号の順) の SHA-256。
    これを口の binary に入れるので、元を 1 か所でも書き換えると、出し直した binary が変わる (= 元の binary は、出し直しの一致を通らない)。
    名前の表も入れるので、別の版の部品に合わせて出した口は、今の部品に合わせて出し直した口と違う (口と部品の組の食い違いも、出し直しの一致が落とす)。lib_names = None は、今の package の部品。"""
    import json
    names = [list(x) for x in (lib_names if lib_names is not None else real_lib()[1])]
    return hashlib.sha256(json.dumps([_plain(contract), _plain(figure), _plain(exprno), names], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).digest()
AUTHZ = "\0authz"


class EmitError(Exception):
    pass


class Emitter:
    def __init__(self, contract, figure, exprno, common=None, lib=None):
        self.c, self.f, self.exprno, self.common = contract, figure, exprno, common
        _bin, self.lib_names, self.L, self.lib_stmts = lib or real_lib()
        L = self.L
        self.NONE_A, self.FALSE_A, self.TRUE_A = L + 64, L + 80, L + 96
        self.lidx = {n: i for i, (n, _a, _b) in enumerate(self.lib_names)}
        self.data = bytearray(RESERVED)
        self.strs = {}
        self.code = []                # [(名前, operand の組)]
        self.locals = {}
        self.ntmp = 0
        self.used = set()
        self.exprs = {e["key"]: e for e in contract["exprs"]}
        self.base = 0                 # 本体の命令の列が、全体の中で始まる位置 (飛び先の index に足す)
        self.authz = None
        self.path_names = []
        self.roles = RG.expr_roles(contract)          # {式の key: 呼んでよい役}。roles を持つ式を呼ぶ段の手前に、確かめを出す
        self.guarded = set()                          # 今の段の手前で、確かめを出した式の key
        self.in_dirty = False                         # 入力を読んだ後、まだ check の段 (検査の誤りを返す所) を通っていない
        self.top_ids = set()                          # main の一番上の並びの段 (id)。check が dirty を消すのは、ここに在る時だけ (分かれの片側の check は、もう片側を覆わない)
        self.fprocs = {p["name"]: p for p in figure.get("procs") or []}
        self.pfix = []                                # [(index of a PCALL in self.code, procedure name)]
        self.in_proc = None                           # the name of the flow procedure being written (None = the main flow)

    # ---- 部品 ----
    def lit(self, s):
        b = s.encode("utf-8")
        if b not in self.strs:
            self.strs[b] = self.L + len(self.data)
            self.data += b
        return self.strs[b], len(b)

    def raw(self, b):
        a = self.L + len(self.data)
        self.data += b
        return a

    def op(self, name, *args):
        self.code.append((name, tuple(args)))

    def call(self, name):
        self.used.add(name)
        self.op("LCALL", self.lidx[name])

    def push_str(self, s):
        p, n = self.lit(s)
        self.op("PUSH", p)
        self.op("PUSH", n)

    def local(self, name):
        if name not in self.locals:
            self.locals[name] = len(self.locals)
        return self.locals[name]

    def tmp(self):
        self.ntmp += 1
        return self.local("\0t%d" % self.ntmp)

    # ---- 式 ----
    def build_list(self, items, extra=()):
        t = self.tmp()
        self.call("v_list")
        self.op("LSET", t)
        for it in items:
            self.op("LGET", t)
            self.ex(it)
            self.call("v_push")
        for name in extra:
            self.op("LGET", t)
            self.call(name)
            self.call("v_push")
        return t

    def ex(self, ir):
        k = ir[0]
        if k == "c":
            v = ir[1]
            if v is None:
                self.op("PUSH", self.NONE_A)
            elif v is True:
                self.op("PUSH", self.TRUE_A)
            elif v is False:
                self.op("PUSH", self.FALSE_A)
            elif isinstance(v, str):
                self.push_str(v)
                self.call("v_lit")
            elif isinstance(v, int):
                if v < -0x80000000 or v > 0xFFFFFFFF:
                    raise EmitError(_t("integer constant %d out of 32-bit range", "整数定数 %d が 32 bit 範囲外") % v)
                self.op("PUSH", v & 0xFFFFFFFF)
                self.call("v_int")
            elif isinstance(v, float):
                if not math.isfinite(v):
                    raise EmitError(_t("non-finite float constant %r cannot be emitted", "有限でない浮動小数定数 %r") % v)
                self.push_str(repr(v))
                self.call("v_flit")
            else:
                raise EmitError(_t("a constant of type %r cannot be emitted (only null, true / false, strings, integers and floats)", "定数の型 %r") % type(v))
        elif k == "l":
            self.op("LGET", self.local(ir[1]))
        elif k == "ctx":
            self.call("ctx_get")
        elif k == "ga":
            self.ex(ir[1])
            self.push_str(ir[2])
            self.call("v_getattr")
        elif k == "gi":
            self.ex(ir[1])
            self.ex(ir[2])
            self.call("v_getitem")
        elif k == "list":
            t = self.build_list(ir[1])
            self.op("LGET", t)
        elif k == "dict":
            t = self.tmp()
            self.call("v_dict")
            self.op("LSET", t)
            for kk, vv in ir[1]:
                if isinstance(kk, list) and len(kk) == 2 and kk[0] == "c" and not isinstance(kk[1], str) and (kk[1] is None or isinstance(kk[1], (bool, int))):
                    # 文字列でない定数の key (null・真偽・整数) は、流れの意味では、応答の JSON の key の文字列に成る (null → "null"・true → "true"・5 → "5")。出す時に、その文字列に直して置く
                    kk = ["c", "null" if kk[1] is None else ("true" if kk[1] is True else ("false" if kk[1] is False else str(kk[1])))]
                if not (isinstance(kk, list) and len(kk) == 2 and kk[0] == "c" and isinstance(kk[1], str)):
                    # 定数でない key は、動く時の型で、文字列への直し方が変わる (null → "null"・入れ物は誤り)。その直しをする共有の部品が無い (v_str_of は "None" を返す) ので、出さない: 直さずに出すと、流れと違う答えの binary に成る
                    raise EmitError(_t("this emitter writes a dict only with constant keys (the key %r is computed when it runs, and no shared procedure turns it into the JSON key the flow means)",
                                       "この出し手が出せる dict の key は、定数だけ (key %r は、動く時に決まる。流れの意味の JSON の key に直す共有の部品が、まだ無い)") % (kk,))
                self.op("LGET", t)
                self.ex(kk)
                self.ex(vv)
                self.call("v_dset")
            self.op("LGET", t)
        elif k == "rows":
            _, key, args, types = ir
            self.need_guard(key)
            cols = self.exprs[key]["cols"]
            t = self.build_list(args)
            spec = b"".join(bytes([COLTYPES[ty], len(n.encode())]) + n.encode() for n, ty in zip(cols, types))
            self.op("PUSH", self.exprno[key])
            self.op("LGET", t)
            self.op("PUSH", self.raw(spec))
            self.op("PUSH", len(cols))
            self.call("x_rows")
        elif k in ("write", "outbox", "enqueue"):
            _, key, args = ir
            key = self.expr_key(k, key)
            self.need_guard(key)
            t = self.build_list(args)
            self.op("PUSH", self.exprno[key])
            self.op("LGET", t)
            self.call("x_exec")
            self.call("v_int")
            r = self.tmp()
            self.op("LSET", r)
            d = self.tmp()
            self.call("v_dict")
            self.op("LSET", d)
            self.op("LGET", d)
            self.ex(["c", "rowcount"])
            self.op("LGET", r)
            self.call("v_dset")
            self.op("LGET", d)
        elif k == "audit":
            _, key, args = ir
            self.need_guard(key)
            ad = self.c["audits"][self.exprs[key]["audit_emit"][0]]
            t = self.build_list([["c", ad["category"]], ["c", ad["action"]]] + list(args), extra=("rv_ridstr", "rv_ipstr"))
            self.op("PUSH", self.exprno[key])
            self.op("LGET", t)
            self.call("x_exec")
            self.op("DROP")
            self.op("PUSH", self.NONE_A)
        elif k == "builtin":
            from bled.flow.check_figure import BUILTINS
            if ir[1] in BUILTIN_OK and not (BUILTIN_OK[ir[1]][0] <= len(ir[2]) and (BUILTIN_OK[ir[1]][1] is None or len(ir[2]) <= BUILTIN_OK[ir[1]][1])):
                raise EmitError(_t("%s takes %s positional arguments in Python and the call gives %d (Python raises TypeError here): fix the call",
                                   "%s の引数は、Python では %s 個。呼びは %d 個 (Python は、ここで TypeError を起こす)。呼びを直す")
                                % (ir[1], "%d..%s" % (BUILTIN_OK[ir[1]][0], BUILTIN_OK[ir[1]][1] if BUILTIN_OK[ir[1]][1] is not None else "any"), len(ir[2])))
            if ir[1] == "sum" and len(ir[2]) == 2:
                raise EmitError(_t("sum with a start value is not written yet (the shared procedure also adds strings, which Python refuses): write sum(x) + start",
                                   "開始の値つきの sum は、まだ出さない (共有の部品は文字列も足すが、Python は断る)。sum(x) + start と書く"))
            if ir[1] not in BUILTIN_OK:
                raise EmitError(_t("this emitter does not write the builtin %r (the shared procedure does not compute it with the meaning of Python yet; rewrite it with a loop or another builtin)",
                                   "この出し手が持たない組み込み %r (共有の部品が、まだ Python の意味で計算しない。for や別の組み込みで書き直す)") % (ir[1],))
            t = self.build_list(ir[2])
            self.op("PUSH", BUILTIN_LEN if ir[1] == "len" else BUILTINS[ir[1]])
            self.op("LGET", t)
            self.call("v_builtin")
        elif k in ("cmp", "not", "isinst"):
            self.cond(ir)                               # a condition as a value: true / false (the readers: v_bool of the condition)
            self.call("v_bool")
        elif k in ("and", "or"):
            # the value of and / or is an operand itself (not true / false), and the right side runs only when needed
            t = self.tmp()
            self.ex(ir[1][0])
            self.op("LSET", t)
            js = []
            for y in ir[1][1:]:
                self.op("LGET", t)
                self.call("v_truthy")
                js.append(len(self.code))
                self.op("JZ" if k == "and" else "JNZ", None)
                self.ex(y)
                self.op("LSET", t)
            for j in js:
                self.code[j] = (self.code[j][0], (len(self.code) + self.base,))
            self.op("LGET", t)
        elif k == "ife":
            t = self.tmp()
            self.cond(ir[1])
            j = len(self.code)
            self.op("JZ", None)
            self.ex(ir[2])
            self.op("LSET", t)
            j2 = len(self.code)
            self.op("JMP", None)
            self.code[j] = ("JZ", (len(self.code) + self.base,))
            self.ex(ir[3])
            self.op("LSET", t)
            self.code[j2] = ("JMP", (len(self.code) + self.base,))
            self.op("LGET", t)
        elif k == "callfn":
            # a procedure of the flow: its own BLEX procedure, placed after the caller (the verifier wants callees after callers: no recursion)
            if ir[1] not in self.fprocs:
                raise EmitError(_t("the flow calls a procedure it does not have: %r", "流れに無い手続き %r を呼ぶ") % (ir[1],))
            params = self.fprocs[ir[1]]["params"]
            if len(ir[2]) != len(params):
                raise EmitError(_t("procedure %r takes %d arguments, the call gives %d", "手続き %r の引数は %d 個、呼びは %d 個") % (ir[1], len(params), len(ir[2])))
            for x in ir[2]:
                self.ex(x)
            self.pfix.append((len(self.code), ir[1]))
            self.op("PCALL", None)
        elif k == "meth":
            name = "m_" + ir[1]
            if name not in self.lidx:
                raise EmitError(_t("the shared library has no procedure for the method %r yet (add one to the method procedures, or write the same with other expressions)",
                                   "共有の部品に、method %r の手続きが、まだ無い (method の部品に足すか、別の式で書く)") % (ir[1],))
            if ir[1] == "items" and not getattr(self, "loop_source", False):
                # Python's items() is a view: as a value (in a response, in list(...)) it is not the list the shared procedure gives
                raise EmitError(_t("items() is written only as the source of a for loop (as a value it is a view in Python, not a list): loop over it with for",
                                   "items() は for で回す所にだけ出せる (値としては、Python では一覧でなく view)。for で回す"))
            self.loop_source = False
            self.ex(ir[2])
            t = self.build_list(ir[3])
            self.op("LGET", t)
            self.call(name)
        elif k == "gad":
            self.ex(ir[1])
            self.push_str(ir[2])
            self.ex(ir[3])
            self.call("v_getattr_d")
        elif k == "sl":
            self.ex(ir[1])
            self.ex(ir[2])
            self.ex(ir[3])
            self.call("v_slice")
        elif k == "bin":
            if ir[1] != "+":
                raise EmitError(_t("this emitter does not write the binary op %r", "この出し手が持たない二項演算 %r") % (ir[1],))
            self.ex(ir[2])
            self.ex(ir[3])
            self.call("v_add")
        elif k == "neg":
            self.ex(ir[1])
            self.call("v_neg")
        elif k == "fn_str":
            self.ex(ir[1])
            self.call("v_str_of")
        elif k == "fstr":
            t = self.tmp()
            self.call("v_list")
            self.op("LSET", t)
            for q in ir[1]:
                self.op("LGET", t)
                if isinstance(q, str):
                    self.push_str(q)
                    self.call("v_lit")
                elif isinstance(q, list) and q and q[0] == "fmt":
                    if len(q) > 2 and q[2]:
                        raise EmitError(_t("f-string format specifier %r cannot be emitted yet", "書式指定付き f-string %r はまだ出せない") % (q[2],))
                    self.ex(q[1])
                    self.call("v_str_of")
                else:
                    raise EmitError(_t("unsupported f-string part %r", "未対応の f-string 部品 %r") % (q,))
                self.call("v_push")
            self.op("LGET", t)
            self.call("v_concat")
        elif k == "first":
            self.ex(ir[1])
            self.call("v_first")
        elif k == "col0":
            self.ex(ir[1])
            self.call("v_col0")
        else:
            raise EmitError(_t("this emitter does not write the expression kind %r", "この出し手が持たない式の種類 %r") % (k,))

    def cond(self, ir):
        """A condition: leaves a raw 0 / 1 (not a value). The same structure as the path readers give a condition:
        a comparison is the shared procedure's answer; not = EQZ; and / or join with a constant 0 / 1 when the left side decides; a constant is its truth;
        any other value is v_truthy of it."""
        k = ir[0]
        if k == "cmp":
            op, a, b = ir[1], ir[2], ir[3]
            if op in ("is", "isnot"):
                if list(b) == ["c", None]:
                    x = a
                elif list(a) == ["c", None]:
                    x = b
                else:
                    raise EmitError(_t("this emitter writes is / is not only against null (identity of other values is not part of the flow's meaning; compare with == or != instead)",
                                       "この出し手が出せる is・is not は、null との比べだけ (ほかの値の同一性は、流れの意味に無い。== か != で比べる)"))
                self.ex(x)
                self.call("v_is_none")
                if op == "isnot":
                    self.op("EQZ")
                return
            if op == "notin":
                self.ex(a)
                self.ex(b)
                self.call("v_in")
                self.op("EQZ")
                return
            if op not in CMP_CALL:
                raise EmitError(_t("this emitter does not write the comparison %r", "この出し手が持たない比べ %r") % (op,))
            self.ex(a)
            self.ex(b)
            self.call(CMP_CALL[op])
            return
        if k == "not":
            self.cond(ir[1])
            self.op("EQZ")
            return
        if k in ("and", "or"):
            js = []
            self.cond(ir[1][0])
            for y in ir[1][1:]:
                js.append(len(self.code))
                self.op("JZ" if k == "and" else "JNZ", None)
                self.cond(y)
            if js:
                j2 = len(self.code)
                self.op("JMP", None)
                for j in js:
                    self.code[j] = (self.code[j][0], (len(self.code) + self.base,))
                self.op("PUSH", 0 if k == "and" else 1)
                self.code[j2] = ("JMP", (len(self.code) + self.base,))
            return
        if k == "isinst":
            code = ISINST_CODE.get(ir[2])
            if code is None:
                raise EmitError(_t("this emitter does not write isinstance kind %r", "この出し手が持たない isinstance 型 %r") % (ir[2],))
            self.ex(ir[1])
            self.op("PUSH", code)
            self.call("v_isinstance")
            return
        if k == "c" and not isinstance(ir[1], (list, dict)):
            self.op("PUSH", 1 if ir[1] else 0)
            return
        self.ex(ir)
        self.call("v_truthy")

    def need_guard(self, key):
        """roles を持つ式を呼ぶ機械語を出す所。その段の手前に、役の確かめが出ていなければ、出さない (確かめ無しで呼ぶ機械語は、作れない)。"""
        if key in self.roles and key not in self.guarded:
            raise EmitError(_t("expression %s declares roles, and this call has no role check before it (the emitter writes the check before the step; this call is in a place it does not cover)",
                               "式 %s は roles を持つのに、この呼び出しの手前に、役の確かめが無い (出し手は、段の手前に確かめを出す。この呼び出しは、それが覆わない所に在る)") % key)

    def guard(self, roles):
        """役の確かめ: 入口で置いた隠しの欄 (券の役に、その役が在るか) のどれかが真なら進む。どれも偽なら、役の門と同じ 403 で終わる。契約の roles だけから出す (流れは、ここに何も書けない)。"""
        js = []
        self.op("LGET", self.local(RG.HIDDEN_LIST))          # 券の roles が list でなければ、どの役も「無い」: すぐ下の 403 へ
        jl = len(self.code)
        self.op("JZ", None)
        for r in roles:
            self.op("LGET", self.local(RG.HIDDEN + r))
            js.append(len(self.code))
            self.op("JNZ", None)
        self.code[jl] = ("JZ", (len(self.code) + self.base,))
        status, code, msg = RG.deny(self.common, roles)
        self.op("PUSH", status)
        self.push_str(code)
        self.push_str(msg)
        self.call("v_lit")
        self.op("PUSH", self.NONE_A)
        self.call("app_err")
        self.op("DROP")
        self.op("PUSH", self.NONE_A)
        self.op("PRET")
        for j in js:
            self.code[j] = ("JNZ", (len(self.code) + self.base,))

    def expr_key(self, kind, name):
        """図の outbox / enqueue が名指す物から、契約の式の key。"""
        if kind == "outbox":
            return next(g["expr"] for g in self.c["egress"] if g["key"] == name)
        if kind == "enqueue":
            return next(q["expr"] for q in self.c["enqueues"] if q["job"] == name)
        return name

    def intobj(self, v):
        if v is None:
            return self.NONE_A
        if not isinstance(v, int):
            raise EmitError(_t("a range bound that is not an integer: %r", "整数でない範囲 %r") % (v,))
        return self.raw(struct.pack("<IIII", 3, 0, v & 0xFFFFFFFF, 0))

    def step_in(self, s):
        fld = next(x for x in self.c["input"]["fields"] if "%s.%s" % (x["in"], x["name"]) == s["field"])
        blk = self.raw(bytes(48))
        words = []
        if fld["in"] == "path":
            self.used.add("req_path")
            words.append((("PUSH", self.path_names.index(fld["name"])), ("LCALL", self.lidx["req_path"])))
        elif fld["in"] == "header":
            p_, n_ = self.lit(fld["name"])
            self.used.add("req_header")
            words.append((("PUSH", p_), ("PUSH", n_), ("LCALL", self.lidx["req_header"])))
        else:
            p_, n_ = self.lit(fld["name"])
            self.used.add("req_query")
            words.append((("PUSH", p_), ("PUSH", n_), ("PUSH", 0), ("LCALL", self.lidx["req_query"])))
        lp, ln = self.lit(s["field"])
        words += [(("PUSH", lp),), (("PUSH", ln),), (("PUSH", QKIND[fld["type"]]),), (("PUSH", 1 if (fld["required"] or fld["in"] == "path") else 0),), (("PUSH", 0),),
                  (("PUSH", self.NONE_A),), (("PUSH", self.intobj(fld.get("min"))),), (("PUSH", self.intobj(fld.get("max"))),),
                  (("PUSH", self.intobj(fld.get("min_len"))),), (("PUSH", self.intobj(fld.get("max_len"))),), (("PUSH", self.NONE_A),)]
        for i, ins in enumerate(words):
            self.op("PUSH", blk)
            for x in ins:
                self.op(*x)
            self.op("ST32", 4 * i)
        self.op("PUSH", blk)
        self.call("param_conv")
        self.op("LSET", self.local(s["to"]))

    def step_body(self, s):
        """本文 (JSON)。欄の型・必須・null は bchk (共有の部品) が見る。範囲 (min・max・長さ・列挙) の宣言がある欄は、まだ出せない。"""
        flds = {x["name"]: x for x in self.c["input"]["fields"] if x["in"] == "body"}
        loc = self.local(s["to"])
        self.op("PUSH", 1 if self.c["input"]["body"]["required"] else 0)
        self.call("body_pre")
        self.op("LSET", loc)
        self.op("LGET", loc)
        self.call("body_is_dict")
        j = len(self.code)
        self.op("JZ", None)
        for nm in s["fields"] or []:
            f = flds[nm]
            if f.get("pattern") is not None or (any(f.get(k) is not None for k in ("min", "max")) and (f["type"] != "int" or not all(isinstance(f.get(k), int) for k in ("min", "max") if f.get(k) is not None))):
                raise EmitError(_t("pattern of a body field, and min / max of a body field that is not an integer, cannot be emitted yet: %s",
                                   "本文の欄の pattern と、整数でない欄の min・max は、まだ出せない: %s") % nm)
            self.op("LGET", loc)
            self.push_str("body." + nm)
            self.push_str(nm)
            self.op("PUSH", BKIND[f["type"]])
            self.op("PUSH", 1 if f["nullable"] else 0)
            self.op("PUSH", 1 if f["required"] else 0)
            self.call("bchk")
            if any(f.get(k) is not None for k in ("min", "max", "min_len", "max_len", "enum")):
                self.field_range(loc, nm, f)
        self.code[j] = ("JZ", (len(self.code) + self.base,))

    def field_range(self, loc, nm, f):
        """本文の欄の、長さの範囲の検査 (lift_fig の field_paths の順: 在る・null でない・文字列なら・一覧なら)。"""
        v = self.local("\0v_" + nm)
        self.op("LGET", loc)
        self.push_str(nm)
        self.op("PUSH", 0)
        self.call("v_getattr_d")
        self.op("LSET", v)
        ends = []                                   # 欄の終わりへ飛ぶ命令の位置
        self.op("LGET", v)
        ends.append(len(self.code))
        self.op("JZ", None)
        self.op("LGET", v)
        self.call("v_is_none")
        ends.append(len(self.code))
        self.op("JNZ", None)
        if f.get("min") is not None or f.get("max") is not None:
            # 数の範囲 (整数の欄): 整数なら、min より小さい → greater_than_equal・max より大きい → less_than_equal (lift_fig の field_paths と同じ順)
            self.op("LGET", v)
            self.op("PUSH", 3)
            self.call("v_isinstance")
            nxt = len(self.code)
            self.op("JZ", None)
            for key, cmpc, typ in (("min", "v_lt", "greater_than_equal"), ("max", "v_gt", "less_than_equal")):
                if f.get(key) is None:
                    continue
                self.op("LGET", v)
                self.ex(["c", f[key]])
                self.call(cmpc)
                skip = len(self.code)
                self.op("JZ", None)
                self.push_str("body." + nm)
                self.push_str(typ)
                self.call("verr_add")
                ends.append(len(self.code))
                self.op("JMP", None)
                self.code[skip] = ("JZ", (len(self.code) + self.base,))
            self.code[nxt] = ("JZ", (len(self.code) + self.base,))
        for tag, names in ((5, ("string_too_short", "string_too_long")), (6, ("too_short", "too_long"))) if (f.get("min_len") is not None or f.get("max_len") is not None) else ():
            self.op("LGET", v)
            self.op("PUSH", tag)
            self.call("v_isinstance")
            nxt = len(self.code)
            self.op("JZ", None)
            for key, typ in (("min_len", names[0]), ("max_len", names[1])):
                if f.get(key) is None:
                    continue
                if key == "min_len":
                    self.op("LGET", v)
                    self.call("v_leni")
                    self.op("PUSH", f[key])
                else:
                    self.op("PUSH", f[key])
                    self.op("LGET", v)
                    self.call("v_leni")
                self.op("LTU")
                skip = len(self.code)
                self.op("JZ", None)
                self.push_str("body." + nm)
                self.push_str(typ)
                self.call("verr_add")
                ends.append(len(self.code))
                self.op("JMP", None)
                self.code[skip] = ("JZ", (len(self.code) + self.base,))
            ends.append(len(self.code))
            self.op("JMP", None)
            self.code[nxt] = ("JZ", (len(self.code) + self.base,))
        if f.get("enum") is not None:
            # 列挙: 値が、契約の enum の一覧に無ければ literal_error (lift_fig の field_paths と同じ: 長さの検査に掛かった値は、ここへ来ない)
            t = self.build_list([["c", x] for x in f["enum"]])
            self.op("LGET", v)
            self.op("LGET", t)
            self.call("v_in")
            skip = len(self.code)
            self.op("JNZ", None)
            self.push_str("body." + nm)
            self.push_str("literal_error")
            self.call("verr_add")
            self.code[skip] = ("JNZ", (len(self.code) + self.base,))
        for i in ends:
            self.code[i] = (self.code[i][0], (len(self.code) + self.base,))

    def step_for(self, s):
        """繰り返し: 要素の並びを v_iter で取り、番号 i を 0 から 1 ずつ。lift_bin の loopc の読み方に合わせた形。"""
        it, i = self.local("\0it%d" % self.ntmp), self.local("\0i%d" % self.ntmp)
        self.ntmp += 1
        self.loop_source = s["in"][0] == "meth" and s["in"][1] == "items"     # only the outermost items() of the loop's source
        self.ex(s["in"])
        self.loop_source = False
        self.call("v_iter")
        self.op("LSET", it)
        self.op("PUSH", 0)
        self.op("LSET", i)
        head = len(self.code)
        self.op("LGET", i)
        self.op("LGET", it)
        self.call("v_list_len")
        self.op("LTU")
        j = len(self.code)
        self.op("JZ", None)
        self.op("LGET", it)
        self.op("LGET", i)
        self.call("v_list_get")
        if isinstance(s["to"], list):
            el = self.tmp()
            self.op("LSET", el)
            for idx_t, vname in enumerate(s["to"]):
                self.op("LGET", el)
                self.ex(["c", idx_t])
                self.call("v_getitem")
                self.op("LSET", self.local(vname))
        else:
            self.op("LSET", self.local(s["to"]))
        cont_slots, break_slots = [], []
        loops = getattr(self, "_loops", None)
        if loops is None:
            loops = self._loops = []
        loops.append((cont_slots, break_slots))
        for st in s["do"]:
            self.step(st)
        loops.pop()
        for idx_c in cont_slots:
            self.code[idx_c] = (self.code[idx_c][0], (len(self.code) + self.base,))
        self.op("LGET", i)
        self.op("PUSH", 1)
        self.op("ADD")
        self.op("LSET", i)
        self.op("JMP", head + self.base)
        end_pc = len(self.code) + self.base
        self.code[j] = ("JZ", (end_pc,))
        for idx_b in break_slots:
            self.code[idx_b] = (self.code[idx_b][0], (end_pc,))

    def step_gate(self, s):
        i = self.authz["gates"].index(s["gate"])
        g = next(x for x in self.c["gates"] if x["key"] == s["gate"])
        if g["kind"] != "role":
            raise EmitError(_t("this emitter does not write the gate kind %r", "この出し手が持たない門の種類 %r") % g["kind"])
        dn = self.common["gate_kinds"]["role"]["deny"][0]
        msg = self.common["texts"][dn["text"][2:]]["s"].replace("{0}", "[" + ", ".join(repr(x) for x in sorted(g["roles"])) + "]")
        self.op("LGET", self.local(AUTHZ))
        self.op("PUSH", i)
        self.call("cell_true")
        j = len(self.code)
        self.op("JNZ", None)
        self.op("PUSH", dn["status"])
        self.push_str(dn["code"])
        self.push_str(msg)
        self.call("v_lit")
        self.op("PUSH", self.NONE_A)
        self.call("app_err")
        self.op("DROP")
        self.op("PUSH", self.NONE_A)
        self.op("PRET")
        self.code[j] = ("JNZ", (len(self.code) + self.base,))

    def step(self, s):
        op = s["op"]
        gs = RG.guards(self.c, s)                       # この段 (中の段を除く) が呼ぶ、roles を持つ式。段の手前に、式ごとの確かめを出す
        if gs and self.in_proc is not None:
            raise EmitError(_t("procedure %s calls an expression that declares roles; the role check is written only in the main flow (call the expression from the main flow and pass the result)",
                               "手続き %s が、roles を持つ式を呼ぶ。役の確かめは main の流れにだけ出せる (式は main で呼び、結果を渡す)") % self.in_proc)
        if op == "return":
            if self.in_proc is None:
                raise EmitError(_t("return is only for a procedure; the main flow ends with end", "return は手続きの中だけ (main は end で終わる)"))
            self.ex(s["v"]) if "v" in s else self.op("PUSH", self.NONE_A)
            self.op("PRET")
            return
        if op == "end" and self.in_proc is not None:
            raise EmitError(_t("end is only for the main flow; a procedure ends with return", "end は main の流れだけ (手続きは return で終わる)"))
        for _key, roles in gs:
            self.guard(roles)
        self.guarded = {k for k, _r in gs}
        # 入力の欄の範囲 (min・max・長さ・enum = 業務の上限) は、入力を読む段が、契約から出した検査で見て、check の段が、誤りを 422 で返す。
        # 入力を読んだ後、check を通る前に、契約の式を呼ぶ機械語は、出さない (範囲の外の入力が、式に届く binary は、作れない)
        if op in ("in", "body"):
            self.in_dirty = True
        elif op == "check":
            if id(s) in self.top_ids:
                self.in_dirty = False
        elif self.in_dirty:
            early = []
            for v_ in s.values():
                RG.called(self.c, v_, early)
            if early:
                raise EmitError(_t("expression %s is called after an input was read and before the check step (the step that returns the input errors): move the check step before this call",
                                   "式 %s を、入力を読んだ後、check の段 (入力の検査の誤りを返す所) を通る前に呼んでいる。check の段を、この呼び出しより前に置く") % early[0])
        if op == "set":
            self.ex(s["v"])
            self.op("LSET", self.local(s["to"]))
        elif op == "do":
            self.ex(s["v"])
            self.op("DROP")
        elif op == "setitem":
            self.ex(s["on"])
            self.ex(s["key"])
            self.ex(s["v"])
            self.call("v_setitem")
        elif op == "authz":
            self.authz = s
            self.op("PUSH", self.exprno[s["expr"]])
            self.call("v_list")
            self.call("x_run")
            self.op("LSET", self.local(AUTHZ))
        elif op == "gate":
            self.step_gate(s)
        elif op == "in":
            self.step_in(s)
        elif op == "body":
            self.step_body(s)
        elif op == "check":
            self.call("verr_flush")
        elif op == "if":
            cond = s["cond"]
            if cond[0] == "role":                                # 役の調べ ["role", R]: 券の役の一覧に R が在るか (相手は、券に決まっている。流れは、相手を書けない)
                cond = ["cmp", "in", ["c", cond[1]], ["ga", ["ctx"], "roles"]]
            if cond[0] == "not" and cond[1][0] not in COND_KINDS:
                self.ex(cond[1])
                self.call("v_truthy")
                j = len(self.code)
                self.op("JNZ", None)
            elif cond[0] == "cmp" and cond[1] == "notin":            # 「一覧に無い」= 「在る」の逆 (在れば、then を飛ばす)
                self.ex(cond[2])
                self.ex(cond[3])
                self.call("v_in")
                j = len(self.code)
                self.op("JNZ", None)
            elif cond[0] == "cmp" and cond[1] in CMP_CALL:
                self.ex(cond[2])
                self.ex(cond[3])
                self.call(CMP_CALL[cond[1]])
                j = len(self.code)
                self.op("JZ", None)
            else:
                self.cond(cond)                     # is / is not null, and / or, not of a condition, a constant, or the truth of any value
                j = len(self.code)
                self.op("JZ", None)
            jop = self.code[j][0]
            for st in s["then"]:
                self.step(st)
            if s["else"]:
                here = len(self.code) + self.base
                falls = self.code[-1][0] != "PRET" or any(n in ("JMP", "JZ", "JNZ") and a[0] == here for n, a in self.code[j + 1:])
                j2 = len(self.code)
                if falls:                           # then が必ず戻る時は、else を飛ばす JMP を置かない (届かない命令は、検証器が断る)
                    self.op("JMP", None)
                self.code[j] = (jop, (len(self.code) + self.base,))
                for st in s["else"]:
                    self.step(st)
                if falls:
                    self.code[j2] = ("JMP", (len(self.code) + self.base,))
            else:
                self.code[j] = (jop, (len(self.code) + self.base,))
        elif op == "for":
            self.step_for(s)
        elif op == "break":
            if not getattr(self, "_loops", None):
                raise EmitError(_t("break outside loop", "繰り返しの外の break"))
            self._loops[-1][1].append(len(self.code))
            self.op("JMP", None)
        elif op == "continue":
            if not getattr(self, "_loops", None):
                raise EmitError(_t("continue outside loop", "繰り返しの外の continue"))
            self._loops[-1][0].append(len(self.code))
            self.op("JMP", None)
        elif op == "fail":
            br = next(b for b in self.c["branches"] if b["key"] == s["branch"])
            text = self.c["texts"][br["text"]]["s"] if not br["text"].startswith("c.") else self.common["texts"][br["text"][2:]]["s"]
            self.op("PUSH", br["status"])
            self.push_str(br["code"])
            self.push_str(text)
            self.call("v_lit")
            self.ex(s["det"])
            self.call("app_err")
            self.op("DROP")
            self.op("PUSH", self.NONE_A)
            self.op("PRET")
        elif op == "end":
            ok = sorted({b["status"] for b in self.c["branches"] if b["by"] == "ok" and "status" in b})
            if ok and ok[0] != 200:
                self.op("PUSH", self.L)
                self.op("PUSH", ok[0])
                self.op("ST32", 20)
            self.ex(s["v"])
            self.op("PRET")
        else:
            raise EmitError(_t("this emitter does not write the step %r", "この出し手が持たない段 %r") % op)

    def build(self):
        if any(g["kind"] not in ("login", "role") for g in self.c["gates"]):
            raise EmitError(_t("this emitter writes only the gate kinds login and role", "この出し手が持たない門の種類 (login・role だけ)"))
        if self.common is None:
            from bled.chain import chain as _C
            self.common = _C.Ctx().common
        trig = self.c["trigger"]
        self.path_names = re.findall(r"\{([^}:]+)(?::[^}]*)?\}", trig["path"])
        # 入口の長さは、番地の値に依らない (PUSH は 5 byte)。仮の番地で 1 度組んで長さを知り、手続きの本体を出し、data が決まってから本当の番地で組み直す
        self.method_k = self.lit(trig["method"])
        self.pieces = [(k, v) for k, v in self._parse_pattern(trig["path"])]
        for k, v in self.pieces:
            if k == "lit":
                self.lit(v)
        head0, _ = self._head(0, 0, 0, 0, 0)
        proc_at = len(head0)
        # 手続き (操作の本体)。飛び先の index は、全体の中の位置で書く
        self.base = proc_at + 1
        self.code = []
        self.top_ids = {id(s) for s in self.f["main"]["steps"]}
        self.in_dirty = False
        if self.roles:
            bad = RG.reserved_names(self.f)
            if bad:
                raise EmitError(_t("a name in the flow starts with NUL (%r): such names are reserved for the emitter", "流れの中の名前が NUL で始まる (%r)。その名前は、出し手の物") % bad[0])
            if any(s.get("op") == "authz" and s.get("expr") in self.roles for s in self.f["main"]["steps"]):
                raise EmitError(_t("the expression read by authz cannot declare roles", "authz が読む式は、roles を持てない"))
            self.call("ctx_get")                      # 券の roles が list か、を、入口で 1 回だけ取る (文字列 "xadminx" や dict {"admin": false} を、役の一覧として読まない)
            self.push_str("roles")
            self.call("v_getattr")
            self.op("PUSH", RG.list_tag())
            self.call("v_isinstance")
            self.op("LSET", self.local(RG.HIDDEN_LIST))
            for r in RG.all_roles(self.c):           # 券の役は、入口で 1 回だけ読む: 役ごとに「券の役の一覧に在るか」を、隠しの欄に置く (流れは、この欄に届かない)
                self.ex(["c", r])
                self.call("ctx_get")
                self.push_str("roles")
                self.call("v_getattr")
                self.call("v_in")
                self.op("LSET", self.local(RG.HIDDEN + r))
        for s in self.f["main"]["steps"]:
            self.step(s)
        end_idx = len(self.code) + self.base
        if (self.code and self.code[-1][0] != "PRET") or any(n in ("JMP", "JZ", "JNZ") and a[0] == end_idx for n, a in self.code):
            self.op("PUSH", self.NONE_A)         # 流れの終わり (分かれの飛び先が、ここに届く時だけ。届かない命令は、検証器が断る)
            self.op("PRET")
        self.write_procs()
        body = self.code
        if SRC_BIND:
            self.raw(src_digest(self.c, self.f, self.exprno, self.lib_names))     # 元の指紋 (どの命令も指さない 32 byte。口の頭の SHA-256 が、これも覆う)
        while len(self.data) % 4:
            self.data.append(0)
        if len(self.data) > DATA_MAX:
            raise EmitError(_t("the mouth's data is %d bytes > %d (too many constants)", "口の data %d byte > %d (定数が多すぎる)") % (len(self.data), DATA_MAX))
        from bled.lib import bledlib
        ctx = self.L + len(self.data)
        for out_size in OUT_SIZES:
            heap_at = ctx + bledlib.CTX_SIZE + out_size
            heap = min(HEAP_WANT, (REGION_MAX - heap_at - 256) & ~7)
            if heap >= HEAP_MIN:
                break
        else:
            raise EmitError(_t("the region is too small (data %d bytes)", "領域が足りない (data %d byte)") % len(self.data))
        out_at = ctx + bledlib.CTX_SIZE
        head, _ = self._head(ctx, out_at, out_size, heap_at, heap, proc_at)
        assert len(head) == proc_at
        code = head + [("PROC", (0, 1))] + body
        enc = B.relocate(code)
        mid = struct.unpack("<I", hashlib.sha256(self.c["id"].encode()).digest()[:4])[0]
        used_exprs = self._used_keys()
        rows = [(no, n) for no, n in self.lib_stmts]            # 共有の部品が呼ぶ式 (利用者の事実・監査)
        rows += [(no, len(self.exprs[k]["args"])) for k, no in sorted(self.exprno.items(), key=lambda x: x[1]) if k in used_exprs]
        rows.append((0xEFFF, self.L // 4))
        for n in sorted(self.used | {"begin", "route", "rv_init", "rv_ctx_build", "set_path", "out_ok"}, key=lambda n: self.lidx[n]):
            _n, nin, nout = self.lib_names[self.lidx[n]]
            rows.append((0xF000 + self.lidx[n], (nin << 8) | nout))
        region = (heap_at + heap + 3) & ~3
        head_b = b"BLEX" + struct.pack("<HH", 1, len(rows)) + struct.pack("<IIII", mid, region, len(enc), len(self.data))
        body_b = b"".join(struct.pack("<HH", a, b) for a, b in rows) + enc + bytes(self.data)
        sha = hashlib.sha256(head_b + b"\0" * 32 + body_b).digest()
        return head_b + sha + body_b

    def write_procs(self):
        """The flow procedures that are called (from the main flow, or from a called procedure), each as a BLEX procedure after the main one.
        Order: every callee after all its callers (the verifier refuses a call to an earlier procedure). A cycle (recursion) is not written."""
        if not self.pfix:
            return

        def calls(steps):
            out = []

            def walk(x):
                if isinstance(x, list):
                    if len(x) >= 2 and x[0] == "callfn" and isinstance(x[1], str) and x[1] not in out:
                        out.append(x[1])
                    for y in x:
                        walk(y)
                elif isinstance(x, dict):
                    for y in x.values():
                        walk(y)
            walk(steps)
            return [n for n in out if n in self.fprocs]
        order, state = [], {}

        def visit(n):
            if state.get(n) == 1:
                raise EmitError(_t("procedure %s calls itself (directly or through others): recursion is not written (write it as a loop)",
                                   "手続き %s が、自分を呼ぶ (直に、またはほかを通して)。再帰は出せない (繰り返しで書く)") % n)
            if state.get(n) == 2:
                return
            state[n] = 1
            for m in calls(self.fprocs[n]["steps"]):
                visit(m)
            state[n] = 2
            order.append(n)
        for n in calls(self.f["main"]["steps"]):
            visit(n)
        order.reverse()                               # callers before callees
        at = {}
        for name in order:
            p = self.fprocs[name]
            start = len(self.code)
            at[name] = start + self.base
            self.code.append(("PROC", (len(p["params"]), 1)))
            saved = self.locals
            self.locals, self.in_proc = {}, name
            for nm in reversed(p["params"]):
                self.op("LSET", self.local(nm))
            for s in p["steps"]:
                self.step(s)
            here = len(self.code) + self.base
            if self.code[-1][0] != "PRET" or any(n in ("JMP", "JZ", "JNZ") and a[0] == here for n, a in self.code[start:]):
                self.op("PUSH", self.NONE_A)
                self.op("PRET")
            self.locals, self.in_proc = saved, None
        for i, name in self.pfix:
            self.code[i] = ("PCALL", (at[name],))

    @staticmethod
    def _parse_pattern(pattern):
        """'/a/{x}/b' -> [('lit', '/a/'), ('par', 0), ('lit', '/b')]"""
        out, pi = [], 0
        for pc in re.split(r"(\{[^}]+\})", pattern):
            if not pc:
                continue
            if pc.startswith("{"):
                out.append(("par", pi))
                pi += 1
            else:
                out.append(("lit", pc))
        return out

    def _head(self, ctx, out_at, out_size, heap_at, heap, proc_at=None):
        """口の入口 (main): begin -> rv_init -> rv_ctx_build -> 経路の照合 (route・set_path) -> pcall 操作 -> out_ok -> 終わる命令。
        conform が読む 3 点 (route の method の文字列・MEQ の経路の固定の部分・最初の PCALL) を保つ。"""
        from bled.lib import bledlib
        O = bledlib.OFFS
        code, labs, fix = [], {}, []

        def op(n, *a):
            code.append((n, tuple(a)))

        def lc(name):
            op("LCALL", self.lidx[name])

        def jump(n, lab):
            fix.append((len(code), lab))
            op(n, 0)

        def put(lab):
            labs[lab] = len(code)

        def pstr(s):
            p_, n_ = self.lit(s)
            op("PUSH", p_)
            op("PUSH", n_)
        OK, I, J = 0, 1, 2
        op("PUSH", ctx)
        op("PUSH", out_at)
        op("PUSH", out_size)
        lc("begin")
        op("PUSH", heap_at)
        op("PUSH", heap_at + heap)
        op("PUSH", ctx)
        lc("rv_init")
        lc("rv_ctx_build")
        op("PUSH", 1)
        op("LSET", OK)
        op("PUSH", 0)
        op("LSET", I)
        pd, pdl = ctx + O["PD"], ctx + O["pdl"]
        for n, (kind, v) in enumerate(self.pieces):
            end = "e%d" % n
            op("LGET", OK)
            jump("JZ", end)
            if kind == "lit":
                k_p, k_n = self.lit(v)
                op("PUSH", pdl)
                op("LD32", 0)
                op("LGET", I)
                op("PUSH", k_n)
                op("ADD")
                op("LTU")                                   # pdl < i + n なら、合わない
                jump("JNZ", "f%d" % n)
                op("PUSH", pd)
                op("LGET", I)
                op("ADD")
                op("PUSH", k_p)
                op("PUSH", k_n)
                op("MEQ")
                jump("JZ", "f%d" % n)
                op("LGET", I)
                op("PUSH", k_n)
                op("ADD")
                op("LSET", I)
                jump("JMP", end)
                put("f%d" % n)
                op("PUSH", 0)
                op("LSET", OK)
            else:
                op("LGET", I)
                op("LSET", J)
                put("w%d" % n)
                op("LGET", J)
                op("PUSH", pdl)
                op("LD32", 0)
                op("LTU")
                jump("JZ", "d%d" % n)
                op("PUSH", pd)
                op("LGET", J)
                op("ADD")
                op("LD8", 0)
                op("PUSH", 47)
                op("EQ")
                jump("JNZ", "d%d" % n)
                op("LGET", J)
                op("PUSH", 1)
                op("ADD")
                op("LSET", J)
                jump("JMP", "w%d" % n)
                put("d%d" % n)
                op("LGET", J)
                op("LGET", I)
                op("EQ")
                jump("JZ", "s%d" % n)
                op("PUSH", 0)
                op("LSET", OK)
                jump("JMP", end)
                put("s%d" % n)
                op("PUSH", v)
                op("PUSH", pd)
                op("LGET", I)
                op("ADD")
                op("LGET", J)
                op("LGET", I)
                op("SUB")
                lc("set_path")
                op("LGET", J)
                op("LSET", I)
            put(end)
        op("LGET", OK)
        jump("JZ", "route")
        op("LGET", I)
        op("PUSH", pdl)
        op("LD32", 0)
        op("EQ")
        op("LSET", OK)
        put("route")
        op("PUSH", ctx)
        op("LGET", OK)
        op("PUSH", self.method_k[0])
        op("PUSH", self.method_k[1])
        lc("route")
        op("PCALL", proc_at if proc_at is not None else 0)
        lc("out_ok")
        op("PUSH", 500)                          # out_ok は戻らない。検証は、main の終わりに「終わる命令」を要る (実行されない)
        op("PUSH", 0)
        op("PUSH", 0)
        op("RESP")
        for at, lab in fix:
            code[at] = (code[at][0], (labs[lab],))
        return code, labs

    def _used_keys(self):
        keys = set()

        def walk(x):
            if isinstance(x, list):
                if len(x) >= 2 and x[0] in ("rows", "write", "audit", "outbox", "enqueue") and isinstance(x[1], str):
                    keys.add(self.expr_key(x[0], x[1]))
                for y in x:
                    walk(y)
            elif isinstance(x, dict):
                if x.get("op") == "authz":
                    keys.add(x["expr"])
                for y in x.values():
                    walk(y)
        walk(self.f["main"]["steps"])
        for name in sorted({n for _i, n in self.pfix}):        # the flow procedures written into this mouth (only those called)
            walk(self.fprocs[name]["steps"])
        return keys


def emit(contract, figure, exprno, common=None, lib=None):
    """戻り = (口の binary, 共有の部品の名前の表)。名前の表は、組んだ lib の物 (手続きの番号の順)。口は、この lib に合わせて組まれる。"""
    e = Emitter(contract, figure, exprno, common, lib)
    return e.build(), [list(x) for x in e.lib_names]


def default_exprno(contract):
    base = contract.get("expr_base") or 10000
    return {e["key"]: base + e["slot"] - 1 for e in contract["exprs"]}
