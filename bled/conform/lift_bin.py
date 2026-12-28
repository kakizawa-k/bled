# -*- coding: utf-8 -*-
"""lift_bin.py — 口の binary (BLEX 3) を、実行せずに、記号のまま流して、「道」の集合に戻す。

頼る物は 2 つだけ: 命令の意味 (FORMAT_orig / blex2 / blex3) と、共有の部品 (lib) の約束 (名前・署名・値の形 = vm\\ABI.md・SIGS.txt)。
**口の出し手 (emit_blex.py) は使わない。** 出し手が替わっても、同じ部品を同じ約束で呼ぶ限り、読める。
読めない形に当たったら、NotModeled (何が要るかの文つき) を上げる。
"""
from __future__ import annotations

import struct

from bled.blex import blex
from bled.conform.aterm import Budget, Decider, NotModeled, Obj, enumerate_paths, freeze

M32 = 0xFFFFFFFF
CMPS = {"v_eq": "==", "v_ne": "!=", "v_lt": "<", "v_le": "<=", "v_gt": ">", "v_ge": ">="}
BINS = {"v_add": "+", "v_sub": "-", "v_mul": "*", "v_truediv": "/", "v_floordiv": "//", "v_mod": "%", "v_pow": "**"}
MAIN_ONLY = ("begin", "route", "rv_init", "rv_ctx_build", "set_path", "out_ok", "out_exc")
INPUT_BODY = ()


class Mouth:
    """口 1 つ (binary + lib の手続きの名前の表 + 式の番号の表)。"""

    def __init__(self, raw, lib_names, exprno):
        self.bx = blex.Blex(raw)
        self.names = [tuple(x) for x in lib_names]            # [(名前, nin, nout)]
        self.no2key = {int(v): k for k, v in exprno.items()}
        self.L = self.bx.L
        self.ins = self.bx.ins
        self.at = {pc: i for i, (pc, _n, _a) in enumerate(self.ins)}
        self.procs = {}                                        # 頭の pc → (nin, nout, 終わりの位置)
        heads = [(pc, a) for pc, n, a in self.ins if n == "PROC"]
        for k, (pc, a) in enumerate(heads):
            end = heads[k + 1][0] if k + 1 < len(heads) else self.bx.ncode
            self.procs[pc] = (a[0], a[1], end)
        self.main_end = heads[0][0] if heads else self.bx.ncode
        self.covered = set()
        self._sum = {}

    # ---- data を読む ----
    def u32(self, addr):
        o = addr - self.L
        if 0 <= o and o + 4 <= len(self.bx.data):
            return struct.unpack_from("<I", self.bx.data, o)[0]
        return None

    def text(self, ptr, n):
        o = ptr - self.L
        if not (0 <= o and o + n <= len(self.bx.data)):
            raise NotModeled("文字列の番地 %d が、口の data の外" % ptr)
        return self.bx.data[o:o + n].decode("utf-8", "replace")

    def const_handle(self, addr, depth=0):
        """定数の object の番地 → A。lib の決まった object (NONE・FALSE・TRUE) と、口の data の中の出来上がった object。"""
        L = self.L
        if addr == L + 64:
            return ("c", None)
        if addr == L + 80:
            return ("c", False)
        if addr == L + 96:
            return ("c", True)
        tag = self.u32(addr)
        if tag is None or depth > 12:
            return ("ptr", addr)
        if tag == 5:
            return ("c", self.text(self.u32(addr + 8), self.u32(addr + 4)))
        if tag == 3:
            v = self.u32(addr + 8)
            return ("c", v - (1 << 32) if v & 0x80000000 else v)
        if tag == 4:
            return ("cf", self.text(self.u32(addr + 16), self.u32(addr + 20)))
        if tag == 6:
            n, arr = self.u32(addr + 4), self.u32(addr + 12)
            return ("list", tuple(self.const_handle(self.u32(arr + 4 * i), depth + 1) for i in range(n)))
        if tag == 7:
            n, ka, va = self.u32(addr + 4), self.u32(addr + 12), self.u32(addr + 16)
            return ("dict", tuple((self.const_handle(self.u32(ka + 4 * i), depth + 1), self.const_handle(self.u32(va + 4 * i), depth + 1)) for i in range(n)))
        return ("ptr", addr)

    # ---- main (入口) の形 ----
    def main_info(self):
        """main から: 経路の method・経路の固定の部分 (MEQ で比べる文字列)・handler の手続きの頭。"""
        ins = [x for x in self.ins if x[0] < self.main_end]
        method, lits, handler = None, [], None
        for i, (pc, n, a) in enumerate(ins):
            if n == "LCALL" and self.names[a[0]][0] == "route" and i >= 2 and ins[i - 1][1] == "PUSH" and ins[i - 2][1] == "PUSH":
                method = self.text(ins[i - 2][2][0], ins[i - 1][2][0])
            if n == "MEQ" and i >= 2 and ins[i - 1][1] == "PUSH" and ins[i - 2][1] == "PUSH":
                lits.append(self.text(ins[i - 2][2][0], ins[i - 1][2][0]))
            if n == "PCALL" and handler is None:
                handler = a[0]
        return dict(method=method, literals=lits, handler=handler)

    # ---- 手続きを流す ----
    def outcomes(self, head):
        """その手続きが、例外を立てたまま戻り得る種類 (番号の集合)。"""
        if head not in self._sum:
            self._sum[head] = None                              # 再帰の印 (BLEX 3 は再帰を拒むので、起きない)
            paths = self.paths(head)
            self._sum[head] = sorted({end[1] for _d, _a, end in paths if end[0] == "exc"}, key=str)
        if self._sum[head] is None:
            raise NotModeled("手続きの再帰")
        return self._sum[head]

    def paths(self, head, budget=4000):
        return enumerate_paths(lambda d: Run(self, head, d).go(), budget)


class Diverged(Exception):
    pass


class Run:
    def __init__(self, m, head, decider):
        self.m, self.head, self.d = m, head, decider
        nin, nout, end = m.procs[head]
        self.nin, self.end = nin, end
        self.stack = [("h", ("param", i)) for i in range(nin)]
        self.loc = {}
        self.mem = {}
        self.exc = 0                  # 0 = 無し・数 = 種類・"sym" = 共有の部品の中で起きた例外 (種類は、受ける側の比べで決まる)
        self.sym_type = None
        self.implicit_done = set()
        self.excv = ("h", ("c", None))
        self.status = None
        self.atoms = []
        self.seen_branch = {}
        self.loop_visits = {}
        self.steps = 0
        self.body_end = None

    # ---- 値 ----
    def A(self, v):
        if v[0] == "h":
            return v[1]
        if v[0] == "k":
            return self.m.const_handle(v[1])
        if v[0] == "r":
            return ("bool", v[1], v[2])
        return ("rawn", v[1])

    def atom(self, *a):
        if self.exc == 0:
            self.atoms.append(freeze(a))

    def is_handler(self, target):
        """飛び先が、try の受け口か (頭で、例外の印を読む: PUSH LIBL+8; LD32 0)。"""
        m = self.m
        i = m.at[target]
        return i + 1 < len(m.ins) and m.ins[i][1] == "PUSH" and m.ins[i][2] == (m.L + 8,) and m.ins[i + 1][1] == "LD32" and m.ins[i + 1][2] == (0,)

    def exc_is(self, ty):
        """記号の例外 (共有の部品の中で起きた物) が、種類 ty か。受ける側の比べの順に、1 つずつ決める。"""
        if ty in (0, 1, 9):
            return False                                        # 0 = 無し・1 = 口が自分で起こす拒否・9 = 未訳。部品の中からは起きない
        if self.sym_type is not None:
            return self.sym_type == ty
        c = self.d.choose(2)
        self.atoms.append(("excis", ty, c == 0))
        if c == 0:
            self.sym_type = ty
        return c == 0

    def decide(self, v, pc, target=None):
        """分かれの値 v (0 / 1) の、この道での真偽。"""
        if v[0] == "x":
            return True
        if v[0] == "x0":
            # 例外の印を見て飛ぶ所。try の受け口へ飛ぶ物は、「この区切りで、部品の中の例外が表に出る」道を 1 本足す
            if target is None or not self.is_handler(target):
                return False
            if self.d.choose(2) == 0:
                return False
            self.atoms.append(("implicit",))
            self.exc, self.sym_type, self.excv = "sym", None, ("h", ("implicit",))
            return True
        if v[0] == "k":
            return v[1] != 0
        if v[0] == "h":
            v = ("r", ("nz", v[1]), False)                      # 値の handle を、そのまま 0 か否かで見る (欄が在るか)
        if v[0] == "r":
            core, neg = v[1], v[2]
            if self.exc != 0 or core == ("dead",):
                return False                                    # 例外が立った後の残りの式: 向きは見ない (atom も書かない)
            if core[0] == "loopc":
                self.loop_visits[pc] = self.loop_visits.get(pc, 0) + 1
                if self.loop_visits[pc] > 3:
                    raise Diverged()                            # 同じ繰り返しの頭を、出ずに回り続ける
                if core[1] != 0:
                    if core[1] != 1:
                        self.atom("loopstep", core[1])          # 位置が 0 → 1 と進んでいない (始まり・進み方が違う)
                    return False != neg                         # 2 周目以降は追わない (出る側)
                c = self.d.choose(2)
                self.atom("loop", core[2], c == 0)
                return (c == 0) != neg
            if core[0] == "gf":
                c = self.d.choose(2)
                self.atom("gate", core[1], c == 0)
                return (c == 0) != neg
            if pc in self.seen_branch and any(v >= 2 for v in self.loop_visits.values()):
                raise Diverged()                                # 1 回で出るはずの繰り返しの中身を、もう 1 度通っている
            if pc in self.seen_branch:
                raise NotModeled("同じ分かれを 2 回通る流れ (while の繰り返し)。繰り返しの条件を、道に書く形が要る")
            self.seen_branch[pc] = 1
            c = self.d.choose(2)
            self.atom("if", core, c == 0)
            return (c == 0) != neg
        raise NotModeled("分かれの条件が、部品の答えでも定数でもない: %r" % (v[:2],))

    def key(self, addr, off):
        if addr[0] == "k":
            return ("abs", (addr[1] + off) & M32)
        if addr[0] == "n" and addr[1][0] == "alloc":
            return ("rel", addr[1][1], off)
        raise NotModeled("番地が、定数でも、割り当てた枠でもない: %r" % (addr[:2],))

    def load(self, addr, off):
        k = self.key(addr, off)
        L = self.m.L
        if k == ("abs", L + 8):
            if self.exc == 0:
                return ("x0",)
            return ("x",) if self.exc == "sym" else ("k", self.exc)
        if k == ("abs", L + 12):
            return self.excv
        if k in self.mem:
            return self.mem[k]
        if k[0] == "abs":
            v = self.m.u32(k[1])
            return ("k", v if v is not None else 0)
        return ("k", 0)

    def store(self, addr, off, val):
        k = self.key(addr, off)
        L = self.m.L
        if k == ("abs", L + 8):
            if val[0] != "k":
                raise NotModeled("例外の印に、定数でない値を書く")
            self.exc = val[1]
            return
        if k == ("abs", L + 20):
            self.status = val[1] if val[0] == "k" else None
            return
        if k[0] == "abs" and L <= k[1] < L + 256:
            raise NotModeled("口が、共有の部品の作業の場所 (VS) に直に書く (番地 LIBL+%d)" % (k[1] - L))
        self.mem[k] = val

    # ---- 流す ----
    def go(self, start=None, stop=None):
        try:
            return self.go1(start, stop)
        except Diverged:
            return tuple(self.atoms), ("diverge",)              # 契約と図の側には無い終わり方 (合わない、になる)

    def go1(self, start=None, stop=None):
        m = self.m
        i = m.at[self.head] + 1 if start is None else start
        while True:
            self.steps += 1
            if self.steps > 200000:
                raise Budget("1 本の道が長すぎる")
            pc, n, a = m.ins[i]
            if stop is not None and pc == stop:
                return tuple(self.atoms), ("stop",)
            if pc >= self.end:
                raise NotModeled("手続きの終わりを越えて流れた")
            m.covered.add(pc)
            st = self.stack
            if n == "PUSH":
                st.append(("k", a[0]))
            elif n == "DROP":
                st.pop()
            elif n == "DUP":
                st.append(st[-1])
            elif n == "SWAP":
                st[-1], st[-2] = st[-2], st[-1]
            elif n == "LGET":
                st.append(self.loc.get(a[0], ("k", 0)))
            elif n == "LSET":
                self.loc[a[0]] = st.pop()
            elif n in blex.BINOPS:
                y, x = st.pop(), st.pop()
                st.append(self.binop(n, x, y))
            elif n == "EQZ":
                x = st.pop()
                if x[0] in ("x0", "x"):
                    x = ("k", 0 if x[0] == "x0" else 1)
                if x[0] == "k":
                    st.append(("k", 1 if x[1] == 0 else 0))
                elif x[0] == "r":
                    st.append(("r", x[1], not x[2]))
                elif x[0] == "h" and self.exc == 0:
                    st.append(("r", ("nz", x[1]), True))
                elif self.exc != 0:
                    st.append(("r", ("dead",), False))          # 例外が立った後の残りの式
                else:
                    raise NotModeled("EQZ の相手が、定数でも条件でもない")
            elif n == "LD32":
                st.append(self.load(st.pop(), a[0]))
            elif n == "ST32":
                v = st.pop()
                self.store(st.pop(), a[0], v)
            elif n in ("JMP", "JZ", "JNZ"):
                if n == "JMP":
                    i = m.at[a[0]]
                    continue
                cv = st.pop()
                if cv[0] == "r" and cv[1][0] == "bodydict":
                    self.body_end = a[0]
                t = self.decide(cv, pc, a[0])
                if (n == "JZ" and not t) or (n == "JNZ" and t):
                    i = m.at[a[0]]
                    continue
            elif n == "PCALL":
                self.pcall(a[0])
            elif n == "LCALL":
                self.lcall(a[0])
                if m.names[a[0]][0] == "bchk" and self.exc == 0:
                    j = self.vfield(i + 1)
                    if j is not None:
                        i = j
                        continue
            elif n == "PRET":
                v = st.pop() if st else ("k", 0)
                if self.exc:
                    return tuple(self.atoms), ("exc", (self.sym_type or "implicit") if self.exc == "sym" else self.exc)
                return tuple(self.atoms), ("ret", freeze(self.A(v)), self.status)
            elif n == "PROC":
                raise NotModeled("手続きの頭へ落ちた")
            else:
                raise NotModeled("手続きの中の命令 %s (要求・DB・応答に直に触る命令は、共有の部品の中だけ、という形を前提にしている)" % n)
            i += 1

    def binop(self, n, x, y):
        if x[0] == "x0":
            x = ("k", 0)
        if y[0] == "x0":
            y = ("k", 0)
        if n == "EQ" and x[0] == "x" and y[0] == "k":
            return ("k", 1 if self.exc_is(y[1]) else 0)
        if n == "EQ" and y[0] == "x" and x[0] == "k":
            return ("k", 1 if self.exc_is(x[1]) else 0)
        if x[0] == "k" and y[0] == "k":
            a, b = x[1], y[1]
            if n == "ADD":
                return ("k", (a + b) & M32)
            if n == "SUB":
                return ("k", (a - b) & M32)
            if n == "MUL":
                return ("k", (a * b) & M32)
            if n == "AND":
                return ("k", a & b)
            if n == "OR":
                return ("k", a | b)
            if n == "XOR":
                return ("k", a ^ b)
            if n == "EQ":
                return ("k", 1 if a == b else 0)
            if n == "LTU":
                return ("k", 1 if a < b else 0)
            if n in ("DIVU", "REMU") and b:
                return ("k", a // b if n == "DIVU" else a % b)
            if n == "SHL":
                return ("k", (a << (b % 32)) & M32)
            if n == "SHRU":
                return ("k", a >> (b % 32))
        if n == "LTU" and x[0] == "k" and y[0] == "n" and y[1][0] == "len":
            return ("r", ("loopc", x[1], y[1][1]), False)
        if n == "LTU" and x[0] == "n" and x[1][0] == "leni" and y[0] == "k":
            return ("r", ("ltu", x[1], y[1]), False)
        if n == "LTU" and x[0] == "k" and y[0] == "n" and y[1][0] == "leni":
            return ("r", ("ltu", x[1], y[1]), False)
        if n == "ADD" and x[0] == "n" and x[1][0] == "alloc" and y[0] == "k":
            raise NotModeled("枠の番地の計算")
        if self.exc != 0:
            return ("r", ("dead",), False)
        raise NotModeled("計算 %s の相手が定数でない (%s・%s)。値の計算は、共有の部品を通す形を前提にしている" % (n, x[0], y[0]))

    def pcall(self, target):
        m = self.m
        if target not in m.procs:
            raise NotModeled("PCALL の先が、手続きの頭でない")
        nin = m.procs[target][0]
        args = [self.stack.pop() for _ in range(nin)][::-1]
        if self.exc != 0:
            self.stack.append(("h", ("dead",)))
            return
        aa = tuple(freeze(self.A(x)) for x in args)
        self.atom("pcall", target, aa)
        outs = m.outcomes(target)
        c = self.d.choose(1 + len(outs)) if outs else 0
        if c:
            self.exc = outs[c - 1]
            if not isinstance(self.exc, int):
                self.exc, self.sym_type = "sym", None
            self.excv = ("h", ("raised",))
            self.stack.append(("h", ("dead",)))
        else:
            self.stack.append(("h", ("pcallres", target, aa)))

    def lcall(self, idx):
        m = self.m
        name, nin, nout = m.names[idx]
        if idx not in m.bx.imports:
            raise NotModeled("取り込みの宣言に無い共有の部品 %s を呼ぶ" % name)
        args = [self.stack.pop() for _ in range(nin)][::-1]
        if self.exc != 0 and name not in ("rt_raise",):
            for _ in range(nout):
                self.stack.append(("h", ("dead",)))
            return
        fn = getattr(self, "L_" + name, None)
        if fn is None:
            if name.startswith("m_"):
                res = self.meth(name[2:], args)
            elif name in CMPS:
                res = ("r", ("cmp", CMPS[name], self.A(args[0]), self.A(args[1])), False)
            elif name in BINS:
                res = ("h", ("bin", BINS[name], self.A(args[0]), self.A(args[1])))
            elif name in INPUT_BODY:
                raise NotModeled("本文 (body) の検査の部品 %s。本文の欄の型・必須・範囲の分かれを、契約の入力の欄から起こして突き合わせる部品が要る" % name)
            elif name in MAIN_ONLY:
                raise NotModeled("入口の部品 %s を、手続きの中で呼ぶ" % name)
            else:
                raise NotModeled("共有の部品 %s の読み方を、まだ持っていない" % name)
        else:
            res = fn(*args)
        if nout == 1:
            self.stack.append(res)
        elif nout != 0:
            raise NotModeled("戻り値が 2 つ以上の部品 %s" % name)

    def vfield(self, i0):
        """本文の欄 1 つの、範囲の検査の部分 (bchk の直後から、その欄の終わりまで) を、そこだけで全部の向きに流して、1 つの atom にまとめる。
        欄どうしの組み合わせで、道が掛け算にならない為。範囲の検査は、検査の誤りを足すだけで、ほかの状態を変えない。"""
        m = self.m
        k, found = i0, None
        while k < len(m.ins):
            pc, n, a = m.ins[k]
            if pc == self.body_end or n in ("JMP", "JZ", "JNZ", "PRET", "PCALL"):
                break
            if n == "LCALL":
                nm = m.names[a[0]][0]
                if nm == "bchk":
                    break
                if nm == "v_getattr_d":
                    found = k
                    break
            k += 1
        if found is None:
            return None
        k = found
        while m.ins[k][1] not in ("JZ", "JNZ"):
            k += 1
            if m.ins[k][1] in ("JMP", "PRET", "PROC"):
                raise NotModeled("本文の欄の範囲の検査の形が、想定と違う")
        skip = m.ins[k][2][0]
        snap = (list(self.stack), dict(self.loc), dict(self.mem))

        def run(d):
            r = Run(m, self.head, d)
            r.stack, r.loc, r.mem, r.body_end = list(snap[0]), dict(snap[1]), dict(snap[2]), self.body_end
            atoms, end = r.go(start=i0, stop=skip)
            if end != ("stop",):
                raise NotModeled("本文の欄の範囲の検査の途中で、手続きが終わる")
            return atoms, end
        paths = enumerate_paths(run, 600)
        self.atom("vfield", tuple(sorted({a for _d, a, _e in paths}, key=repr)))
        return m.at[skip]

    def strarg(self, p, n):
        if p[0] != "k" or n[0] != "k":
            raise NotModeled("文字列 (番地・長さ) が定数でない")
        return self.m.text(p[1], n[1])

    def obj(self, v, what):
        a = self.A(v)
        if not isinstance(a, Obj):
            raise NotModeled("%s の相手が、その場で作った入れ物でない" % what)
        return a

    # ---- 共有の部品の読み方 (約束 = vm\ABI.md・SIGS.txt) ----
    def L_v_list(self):
        return ("h", Obj("list"))

    def L_v_dict(self):
        return ("h", Obj("dict"))

    def L_v_push(self, o, x):
        self.obj(o, "v_push").items.append(self.A(x))

    def L_v_dset(self, o, k, v):
        self.obj(o, "v_dset").items.append((self.A(k), self.A(v)))

    def L_v_lit(self, p, n):
        return ("h", ("c", self.strarg(p, n)))

    def L_v_int(self, x):
        if x[0] == "k":
            v = x[1]
            return ("h", ("c", v - (1 << 32) if v & 0x80000000 else v))
        return ("h", ("int", x[1]))

    def L_v_flit(self, p, n):
        return ("h", ("cf", repr(float(self.strarg(p, n)))))

    def L_v_getattr(self, x, p, n):
        return ("h", ("ga", self.A(x), self.strarg(p, n)))

    def L_v_getattr_d(self, x, p, n, d):
        return ("h", ("gad", self.A(x), self.strarg(p, n), self.A(d)))

    def L_v_getitem(self, x, k):
        return ("h", ("gi", self.A(x), self.A(k)))

    def L_v_slice(self, x, a, b):
        return ("h", ("sl", self.A(x), self.A(a), self.A(b)))

    def L_v_neg(self, x):
        return ("h", ("neg", self.A(x)))

    def L_v_in(self, a, b):
        return ("r", ("cmp", "in", self.A(a), self.A(b)), False)

    def L_v_list_in(self, a, b):
        return ("r", ("list_in", self.A(a), self.A(b)), False)

    def L_v_is_none(self, a):
        return ("r", ("isnone", self.A(a)), False)

    def L_v_isinstance(self, a, code):
        if code[0] != "k":
            raise NotModeled("isinstance の型の番号が定数でない")
        return ("r", ("isinst", self.A(a), code[1]), False)

    def L_v_truthy(self, a):
        return ("r", ("truthy", self.A(a)), False)

    def L_v_bool(self, r):
        if r[0] == "k":
            return ("h", ("c", r[1] != 0))
        if r[0] == "r":
            return ("h", ("bool", r[1], r[2]))
        raise NotModeled("v_bool の相手が条件でない")

    def L_v_builtin(self, code, args):
        if code[0] != "k":
            raise NotModeled("組み込みの番号が定数でない")
        return ("h", ("builtin", code[1], self.A(args)))

    def L_v_range(self, a, b, c):
        return ("h", ("range", self.A(a), self.A(b), self.A(c)))

    def meth(self, name, args):
        o, al = self.A(args[0]), self.A(args[1])
        self.atom("meth", name, o, al)
        return ("h", ("methres", name, freeze(o), freeze(al)))

    def L_v_setitem(self, o, k, v):
        self.atom("setitem", self.A(o), self.A(k), self.A(v))

    def L_v_first(self, x):
        return ("h", ("first", self.A(x)))

    def L_v_one(self, x):
        return ("h", ("one", self.A(x)))

    def L_v_col0(self, x):
        return ("h", ("col0", self.A(x)))

    def L_v_iter(self, x):
        return ("h", ("iter", freeze(self.A(x))))

    def L_v_list_len(self, it):
        return ("n", ("len", self.A(it)))

    def L_v_list_get(self, it, idx):
        return ("h", ("elem", self.A(it), idx[1] if idx[0] == "k" else "?"))

    def L_v_concat(self, lst):
        return ("h", ("fstr", freeze(self.obj(lst, "v_concat"))[1]))

    def L_v_str_of(self, x):
        return ("h", ("str", self.A(x)))

    def L_v_fmt(self, x, p, n):
        return ("h", ("fmt", self.A(x), self.strarg(p, n)))

    def L_ctx_get(self):
        return ("h", ("ctx",))

    def L_rv_ridstr(self):
        return ("h", ("rid",))

    def L_rv_ipstr(self):
        return ("h", ("ip",))

    def L_rt_alloc(self, n):
        self.nalloc = getattr(self, "nalloc", 0) + 1
        return ("n", ("alloc", self.nalloc))

    def exprkey(self, no):
        if no[0] != "k":
            raise NotModeled("式の番号が、実行の時に決まる")
        if no[1] not in self.m.bx.exprs:
            raise NotModeled("口の式の表に無い番号 %d を呼ぶ" % no[1])
        return self.m.no2key.get(no[1], "?%d" % no[1])

    def L_x_rows(self, no, args, spec, ncols):
        key = self.exprkey(no)
        aa = freeze(self.A(args))
        cols = []
        if spec[0] == "k" and ncols[0] == "k":
            o = spec[1] - self.m.L
            d = self.m.bx.data
            for _ in range(ncols[1]):
                tc, ln = d[o], d[o + 1]
                cols.append((d[o + 2:o + 2 + ln].decode("utf-8", "replace"), tc))
                o += 2 + ln
        self.atom("call", "rows", key, aa, tuple(cols))
        return ("h", ("rows", key, aa))

    def L_x_exec(self, no, args):
        key = self.exprkey(no)
        aa = freeze(self.A(args))
        self.atom("call", "exec", key, aa, ())
        return ("n", ("exec", key, aa))

    def L_x_run(self, no, args):
        key = self.exprkey(no)
        self.atom("call", "run", key, freeze(self.A(args)), ())
        return ("k", 1)                                        # 失敗の側 (DB の誤り) は、共有の部品が例外にする。ここでは追わない

    def L_cell_true(self, row, i):
        if i[0] != "k":
            raise NotModeled("門の事実の列の番号が定数でない")
        return ("r", ("gf", i[1]), False)

    def _apperr(self, kind, st, cp, cl, msg, det):
        if st[0] != "k":
            raise NotModeled("拒否の状態 code が定数でない")
        e = (kind, st[1], self.strarg(cp, cl), freeze(self.A(msg)), freeze(self.A(det)))
        self.atom(*e)
        self.exc = 1
        self.excv = ("h", ("apperr",) + e[1:])
        return ("h", ("c", None))

    def L_app_err(self, st, cp, cl, msg, det):
        return self._apperr("err", st, cp, cl, msg, det)

    def L_app_err0(self, st, cp, cl, msg, det):
        return self._apperr("err0", st, cp, cl, msg, det)

    def L_rt_raise(self, t, v):
        if t[0] == "x":                                        # 受けた例外 (部品の中で起きた物) を、そのまま上へ
            if self.exc == 0:
                self.atom("raise", self.sym_type or "implicit", self.A(v))
                self.exc, self.excv = "sym", v
            return
        if t[0] != "k":
            raise NotModeled("例外の種類が定数でない")
        if self.exc == 0:
            self.atom("raise", t[1], self.A(v))
            self.exc = t[1]
            self.excv = v

    def L_verr_flush(self):
        self.atom("check")

    def L_verr_add(self, lp, ll, tp, tl):
        self.atom("verr", self.strarg(lp, ll), self.strarg(tp, tl))

    def L_body_pre(self, req):
        if req[0] != "k":
            raise NotModeled("本文が必須かの旗が定数でない")
        self.atom("body", req[1])
        return ("h", ("body", req[1]))

    def L_body_is_dict(self, x):
        return ("r", ("bodydict", self.A(x)), False)

    def L_bchk(self, x, lp, ll, np_, nl, kind, nullable, req):
        self.atom("bchk", self.A(x), self.strarg(lp, ll), self.strarg(np_, nl), kind[1], nullable[1], req[1])

    def L_v_leni(self, x):
        return ("n", ("leni", self.A(x)))

    def L_req_path(self, i):
        return ("h", ("reqpath", i[1] if i[0] == "k" else None))

    def L_req_header(self, p, n):
        return ("h", ("reqheader", self.strarg(p, n)))

    def L_req_query(self, p, n, islist):
        return ("h", ("reqquery", self.strarg(p, n)))

    def L_param_conv(self, blk):
        if blk[0] != "k":
            raise NotModeled("param_conv の block の番地が定数でない")
        w = [self.mem.get(("abs", blk[1] + 4 * i), ("k", 0)) for i in range(12)]
        loc = self.strarg(w[1], w[2])
        raw = self.A(w[0])
        # (生の値の出どころ, 欄の名前, 種類, 必須, 一覧か, 既定値, 下限, 上限, 最短, 最長, 許す値)
        spec = (raw, loc, w[3][1] if w[3][0] == "k" else None, w[4][1] if w[4][0] == "k" else None, w[5][1] if w[5][0] == "k" else None) + tuple(freeze(self.A(x)) for x in w[6:12])
        self.atom("param", *spec)
        return ("h", ("in", loc))
