"""rvc.py -- 手続きを「Python の部分集合」で書いて、BLEX 3 の命令の列 (LibBuilder の Proc) にする小さな変換 (・A2/A3 も使ってよい)。

書き方 (すべて u32 の値。符号つきの比較は lts / les / sx の macro):
    def v_push(l, v):                 # 引数 = 局所。-> N で戻り値の数 (無ければ 0)
        n = ld32(l, 4)                # 局所は代入で作る (最初に全部 0)
        if n >= ld32(l, 8):
            ...
        return a, b                   # 複数の戻り値
    x, y = f(a)                       # 複数の戻り値の受け
文: 代入・複合代入 (+= など)・式の文 (呼び出し)・if / elif / else・while (break / continue)・return・pass。
式: 整数・名・+ - * // % & | ^ << >> (// = divu・% = remu・>> = shru)・== != < <= > >= (符号なし)・and / or (短絡)・not・- (単項)・~・a if c else b・呼び出し。
組み込み:
    ld8(a[,off]) ld32(a[,off]) st8(a[,off],v) st32(a[,off],v) cpy(dst,src,n) meq(a,b,n)
    V(off) = VS の語を読む  setV(off,v) = 書く   (off = HP / HEND / EXC ... の名前 = rvabi の定数)
    S("text") = 定数の番地  SL("text") = その長さ (byte)
    NONE TRUE FALSE LIBL = 番地   名前の定数 (T_INT など) は整数
    lts(a,b) les(a,b) gts(a,b) ges(a,b) = 符号つきの比較・sx(a) = 符号 (0 / 0xFFFFFFFF)
呼び出し先 = 同じ lib の手続き (pcall)。署名 (nin / nout) は def から取る (ほかの物は SIGS に足す)。
"""
from __future__ import annotations

import ast
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.lib import rvabi  # noqa: E402

M32 = 0xFFFFFFFF


class CompileError(Exception):
    pass


CONSTS = {k: v for k, v in vars(rvabi).items() if k.isupper() and isinstance(v, int)}
CONSTS.update(dict(NO_VAL=0xFFFFFFFF, TOO_BIG=0xFFFFFFFE, M1=0xFFFFFFFF, SIGN=0x80000000))
NAMES = {"NONE": "LIBL+64", "FALSE": "LIBL+80", "TRUE": "LIBL+96", "LIBL": "LIBL"}

# 手続きの署名 (名前 -> (nin, nout))。def を読むたびに足す。ほかの物は先に register_sigs で足せる
SIG = {"rt_lget": (2, 1), "rt_dkey": (2, 1), "rt_dval": (2, 1)}     # lget / dkey / dval の macro が呼ぶ手続き (rvlib_core が持つ)

MACRO_SRC = {
    "lts": ("a,b", "(a ^ 0x80000000) < (b ^ 0x80000000)"),
    "les": ("a,b", "(a ^ 0x80000000) <= (b ^ 0x80000000)"),
    "gts": ("a,b", "(a ^ 0x80000000) > (b ^ 0x80000000)"),
    "ges": ("a,b", "(a ^ 0x80000000) >= (b ^ 0x80000000)"),
    "sx": ("a", "0 - (a >> 31)"),
    # 値の部品の欄 (handle h)
    "tag": ("h", "ld32(h)"),
    "slen": ("h", "ld32(h, 4)"),
    "sptr": ("h", "ld32(h, 8)"),
    "lget": ("l,i", "rt_lget(l, i)"),
    "dkey": ("d,i", "rt_dkey(d, i)"),
    "dval": ("d,i", "rt_dval(d, i)"),
    "lset": ("l,i,v", "st32(ld32(l, 12) + (i << 2), v)"),
    "dvset": ("d,i,v", "st32(ld32(d, 16) + (i << 2), v)"),
    "PUT": ("x", "rt_sb_put(S(x), SL(x))"),
    "WS": ("c", "(c == 32) or (c - 9 <= 4) or (c - 28 <= 3)"),
    "OOM": ("", "st32(V(EXC) & 0, 1)"),
    "ARG": ("args,i", "(lget(args, i) if i < ld32(args, 4) else 0)"),
    "ISINT": ("h", "(0xC >> ld32(h)) & 1"),
    "ISNUM": ("h", "(0x10C >> ld32(h)) & 1"),
    "ISCONT": ("h", "(0x4C0 >> ld32(h)) & 1"),
    "TAGIN": ("t,m", "(m >> t) & 1"),
}
MACROS = {}
for _n, (_ps, _e) in MACRO_SRC.items():
    MACROS[_n] = ([x.strip() for x in _ps.split(",") if x.strip()], ast.parse(_e, mode="eval").body)


def register_sigs(src_or_dict):
    if isinstance(src_or_dict, dict):
        SIG.update(src_or_dict)
        return
    for fd in _defs(src_or_dict):
        SIG[fd.name] = _sig(fd)


def _defs(src):
    return [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)]


def _sig(fd):
    nin = len(fd.args.args)
    nout = 0
    if fd.returns is not None:
        if not isinstance(fd.returns, ast.Constant) or not isinstance(fd.returns.value, int):
            raise CompileError("%s: -> の後は整数" % fd.name)
        nout = fd.returns.value
    return nin, nout


class _Sub(ast.NodeTransformer):
    def __init__(self, m):
        self.m = m

    def visit_Name(self, n):
        if n.id in self.m:
            return copy.deepcopy(self.m[n.id])
        return n


def _expand(name, args):
    params, body = MACROS[name]
    if len(params) != len(args):
        raise CompileError("macro %s の引数の数" % name)
    return _Sub(dict(zip(params, args))).visit(copy.deepcopy(body))


class Fn:
    def __init__(self, p, fd):
        self.p, self.fd = p, fd
        self.loops = []            # [(top, end)]
        self.fname = fd.name

    def err(self, n, msg):
        raise CompileError("%s 行 %s: %s" % (self.fname, getattr(n, "lineno", "?"), msg))

    def e(self, line):
        self.p.emit(line)

    # ---- 式 ----
    def addr(self, n):
        """(基底の式, 定数 offset)"""
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            if isinstance(n.right, ast.Constant) and isinstance(n.right.value, int) and 0 <= n.right.value < 4096:
                return n.left, n.right.value
            if isinstance(n.left, ast.Constant) and isinstance(n.left.value, int) and 0 <= n.left.value < 4096:
                return n.right, n.left.value
        return n, 0

    def const_int(self, n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, bool)):
            return int(n.value)
        if isinstance(n, ast.Name) and n.id in CONSTS and n.id not in self.p.vars:
            return CONSTS[n.id]
        return None

    def ex(self, n):
        e = self.e
        c = self.const_int(n)
        if c is not None:
            e("push %d" % (c & M32))
            return
        if isinstance(n, ast.Name):
            if n.id in self.p.vars:
                e("lget %d" % self.p.vars[n.id][1])
            elif n.id in NAMES:
                e("push %s" % NAMES[n.id])
            else:
                self.err(n, "未定義の名 " + n.id)
        elif isinstance(n, ast.BinOp):
            lc, rc = self.const_int(n.left), self.const_int(n.right)
            ops = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.FloorDiv: "divu", ast.Mod: "remu", ast.BitAnd: "and",
                   ast.BitOr: "or", ast.BitXor: "xor", ast.LShift: "shl", ast.RShift: "shru"}
            op = ops.get(type(n.op))
            if op is None:
                self.err(n, "未対応の演算")
            if lc is not None and rc is not None and op in ("add", "sub", "mul", "and", "or", "xor", "shl"):
                f = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b, "and": lambda a, b: a & b,
                     "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b, "shl": lambda a, b: a << (b & 31)}[op]
                e("push %d" % (f(lc, rc) & M32))
                return
            self.ex(n.left)
            self.ex(n.right)
            e(op)
        elif isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not):
                self.ex(n.operand)
                e("eqz")
            elif isinstance(n.op, ast.USub):
                e("push 0")
                self.ex(n.operand)
                e("sub")
            elif isinstance(n.op, ast.Invert):
                self.ex(n.operand)
                e("push %d" % M32)
                e("xor")
            else:
                self.err(n, "未対応の単項")
        elif isinstance(n, ast.Compare):
            if len(n.ops) != 1:
                self.err(n, "比較は 1 つだけ")
            op, a, b = n.ops[0], n.left, n.comparators[0]
            if self.const_int(b) == 0 and isinstance(op, (ast.Eq, ast.NotEq)):
                self.ex(a)
                e("eqz")
                if isinstance(op, ast.NotEq):
                    e("eqz")
                return
            if isinstance(op, (ast.Gt, ast.LtE)) and self.const_int(b) is not None:
                self.ex(b)                  # 定数は先に積んでよい (swap が要らない)
                self.ex(a)
                e("ltu")
                if isinstance(op, ast.LtE):
                    e("eqz")
                return
            self.ex(a)
            self.ex(b)
            if isinstance(op, ast.Eq):
                e("eq")
            elif isinstance(op, ast.NotEq):
                e("eq"); e("eqz")
            elif isinstance(op, ast.Lt):
                e("ltu")
            elif isinstance(op, ast.GtE):
                e("ltu"); e("eqz")
            elif isinstance(op, ast.Gt):
                e("swap"); e("ltu")
            elif isinstance(op, ast.LtE):
                e("swap"); e("ltu"); e("eqz")
            else:
                self.err(n, "未対応の比較")
        elif isinstance(n, ast.BoolOp):
            lab = self.p.label("B")
            jop = "jz" if isinstance(n.op, ast.And) else "jnz"
            for i, v in enumerate(n.values):
                self.ex(v)
                if i < len(n.values) - 1:
                    e("dup")
                    e("%s %s" % (jop, lab))
                    e("drop")
            self.p.put(lab)
        elif isinstance(n, ast.IfExp):
            l1, l2 = self.p.label("T"), self.p.label("U")
            self.ex(n.test)
            e("jz %s" % l1)
            self.ex(n.body)
            e("jmp %s" % l2)
            self.p.put(l1)
            self.ex(n.orelse)
            self.p.put(l2)
        elif isinstance(n, ast.Call):
            self.call(n, True)
        else:
            self.err(n, "未対応の式 " + type(n).__name__)

    def call(self, n, want):
        """want = 値が要る (式の中)。式の文では want=False (値は捨てる)"""
        e = self.e
        if not isinstance(n.func, ast.Name):
            self.err(n, "呼び出しは名前だけ")
        f, a = n.func.id, n.args
        if n.keywords:
            self.err(n, "keyword 引数は無い")
        if f in MACROS:
            r = _expand(f, a)
            if want:
                self.ex(r)
            else:
                self.stmt_expr(r)
            return
        if f in ("ld8", "ld32"):
            base, off = (a[0], 0) if len(a) == 1 else (a[0], self.const_int(a[1]))
            if len(a) == 1:
                base, off = self.addr(a[0])
                if isinstance(base, ast.Name) and base.id == "LIBL":
                    base, off = ast.Constant(value=0), off
                    e("push LIBL+%d" % off)
                    e("%s 0" % f)
                    if not want:
                        e("drop")
                    return
            elif off is None:
                self.err(n, "ld の offset は定数")
            self.ex(base)
            e("%s %d" % (f, off))
            if not want:
                e("drop")
            return
        if f in ("st8", "st32"):
            if len(a) == 2:
                base, off = self.addr(a[0])
                v = a[1]
            else:
                base, off, v = a[0], self.const_int(a[1]), a[2]
                if off is None:
                    self.err(n, "st の offset は定数")
            if isinstance(base, ast.Name) and base.id == "LIBL":
                e("push LIBL+%d" % off)
                off = 0
            else:
                self.ex(base)
            self.ex(v)
            e("%s %d" % (f, off))
            return
        if f == "cpy":
            for x in a:
                self.ex(x)
            e("cpy")
            return
        if f == "meq":
            for x in a:
                self.ex(x)
            e("meq")
            if not want:
                e("drop")
            return
        if f == "V":
            e("push LIBL+%d" % self.const_int(a[0]))
            e("ld32 0")
            if not want:
                e("drop")
            return
        if f == "setV":
            e("push LIBL+%d" % self.const_int(a[0]))
            self.ex(a[1])
            e("st32 0")
            return
        if f in ("S", "SL"):
            if not (isinstance(a[0], ast.Constant) and isinstance(a[0].value, str)):
                self.err(n, "S() は文字列の定数")
            k = self.p.k(a[0].value)
            e("push %s" % k.name if f == "S" else "push %d" % k.n)
            return
        if f not in SIG:
            self.err(n, "署名の無い手続き " + f)
        nin, nout = SIG[f]
        if len(a) != nin:
            self.err(n, "%s の引数は %d 個 (%d 個渡した)" % (f, nin, len(a)))
        for x in a:
            self.ex(x)
        e("pcall %s" % f)
        if nout == 0 and want:
            self.err(n, "%s は値を返さない" % f)
        if not want:
            for _ in range(nout):
                e("drop")

    def stmt_expr(self, n):
        if isinstance(n, ast.Call):
            self.call(n, False)
        else:
            self.err(n, "式の文は呼び出しだけ")

    # ---- 文 ----
    def set_var(self, name, n):
        if name not in self.p.vars:
            self.err(n, "未定義の局所 " + name)
        self.e("lset %d" % self.p.vars[name][1])

    def block(self, stmts):
        """戻り = この列が最後まで落ちない (終わる) か"""
        for s in stmts:
            if self.stmt(s):
                return True
        return False

    def stmt(self, s):
        e = self.e
        p = self.p
        if isinstance(s, ast.Assign):
            if len(s.targets) != 1:
                self.err(s, "代入の左は 1 つ")
            t = s.targets[0]
            if isinstance(t, ast.Name):
                self.ex(s.value)
                self.set_var(t.id, s)
            elif isinstance(t, ast.Tuple):
                names = [x.id for x in t.elts]
                if isinstance(s.value, ast.Tuple):
                    if len(s.value.elts) != len(names):
                        self.err(s, "代入の数が合わない")
                    for v in s.value.elts:
                        self.ex(v)
                else:
                    if not isinstance(s.value, ast.Call):
                        self.err(s, "複数の代入の右は呼び出しか tuple")
                    self.call(s.value, True)
                    nout = SIG.get(s.value.func.id, (0, 0))[1]
                    if nout != len(names):
                        self.err(s, "戻り値の数 %d ≠ 左の数 %d" % (nout, len(names)))
                for nm in reversed(names):
                    self.set_var(nm, s)
            else:
                self.err(s, "代入の左は名前か tuple")
            return False
        if isinstance(s, ast.AugAssign):
            ops = {ast.Add: "add", ast.Sub: "sub", ast.Mult: "mul", ast.BitAnd: "and", ast.BitOr: "or", ast.BitXor: "xor",
                   ast.LShift: "shl", ast.RShift: "shru", ast.FloorDiv: "divu", ast.Mod: "remu"}
            op = ops.get(type(s.op))
            if op is None or not isinstance(s.target, ast.Name):
                self.err(s, "未対応の複合代入")
            self.ex(s.target)
            self.ex(s.value)
            e(op)
            self.set_var(s.target.id, s)
            return False
        if isinstance(s, ast.Expr):
            if isinstance(s.value, ast.Constant):       # docstring
                return False
            self.stmt_expr(s.value)
            return False
        if isinstance(s, ast.Pass):
            return False
        if isinstance(s, ast.Return):
            vals = []
            if s.value is not None:
                vals = list(s.value.elts) if isinstance(s.value, ast.Tuple) else [s.value]
            if len(vals) != self.nout:
                self.err(s, "戻り値の数 %d ≠ 宣言 %d" % (len(vals), self.nout))
            for v in vals:
                self.ex(v)
            e("pret")
            return True
        if isinstance(s, ast.If):
            l_else, l_end = p.label("E"), p.label("N")
            self.cond_jump(s.test, l_else, False)
            t1 = self.block(s.body)
            if s.orelse:
                if not t1:
                    e("jmp %s" % l_end)
                p.put(l_else)
                t2 = self.block(s.orelse)
                p.put(l_end)
                return t1 and t2
            p.put(l_else)
            return False
        if isinstance(s, ast.While):
            top, end = p.label("W"), p.label("X")
            p.put(top)
            infinite = self.const_int(s.test) not in (None, 0)
            if not infinite:
                self.cond_jump(s.test, end, False)
            self.loops.append((top, end))
            t = self.block(s.body)
            self.loops.pop()
            if not t:
                e("jmp %s" % top)
            p.put(end)
            return infinite and not self._has_break(s)
        if isinstance(s, ast.Break):
            e("jmp %s" % self.loops[-1][1])
            return True
        if isinstance(s, ast.Continue):
            e("jmp %s" % self.loops[-1][0])
            return True
        self.err(s, "未対応の文 " + type(s).__name__)

    def _has_break(self, w):
        for n in ast.walk(w):
            if isinstance(n, ast.Break):
                return True
        return False

    def cond_jump(self, test, label, jump_if_true):
        """test が真 (jump_if_true) / 偽 (not jump_if_true) の時 label へ飛ぶ。and / or / not / == 0 は値を作らずに飛ぶ"""
        e = self.e
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            return self.cond_jump(test.operand, label, not jump_if_true)
        if isinstance(test, ast.BoolOp):
            vals = test.values
            is_and = isinstance(test.op, ast.And)
            if is_and != jump_if_true:       # (and で偽へ飛ぶ) / (or で真へ飛ぶ): どれか 1 つで飛べばよい
                for v in vals:
                    self.cond_jump(v, label, jump_if_true)
            else:                            # (and で真へ飛ぶ) / (or で偽へ飛ぶ): 最後だけが決める
                skip = self.p.label("K")
                for v in vals[:-1]:
                    self.cond_jump(v, skip, not jump_if_true)
                self.cond_jump(vals[-1], label, jump_if_true)
                self.p.put(skip)
            return
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and self.const_int(test.comparators[0]) == 0                 and isinstance(test.ops[0], (ast.Eq, ast.NotEq)):
            self.ex(test.left)
            want_true = isinstance(test.ops[0], ast.NotEq)       # x != 0 は x が真
            e("%s %s" % ("jnz" if want_true == jump_if_true else "jz", label))
            return
        self.ex(test)
        e("%s %s" % ("jnz" if jump_if_true else "jz", label))


def peephole(lines):
    """eqz の後の jz / jnz は、向きを変えて eqz を消す。eqz eqz の後の jz / jnz は、両方消す"""
    out = []
    for ln in lines:
        if ln.startswith(("jz ", "jnz ")) and out and out[-1] == "eqz":
            out.pop()
            if out and out[-1] == "eqz":          # eqz eqz jz = jz
                out.pop()
                out.append(ln)
            else:
                out.append(("jnz " if ln.startswith("jz ") else "jz ") + ln.split()[1])
            continue
        out.append(ln)
    return out


def compile_defs(L, src, size_report=None):
    """src の def を全部 L (LibBuilder) の手続きにする。署名は先に全部登録する"""
    fds = _defs(src)
    for fd in fds:
        SIG[fd.name] = _sig(fd)
    for fd in fds:
        nin, nout = SIG[fd.name]
        p = L.defproc(fd.name, nin, nout)
        names = [a.arg for a in fd.args.args]
        if nin:
            p.args(*names)
        # 局所を先に全部作る
        for n in ast.walk(fd):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    for x in (t.elts if isinstance(t, ast.Tuple) else [t]):
                        if isinstance(x, ast.Name):
                            p.var(x.id)
            elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
                p.var(n.target.id)
        f = Fn(p, fd)
        f.nout = nout
        try:
            term = f.block(fd.body)
        except CompileError:
            raise
        if not term:
            if nout:
                raise CompileError("%s: 最後が return で終わらない" % fd.name)
            p.emit("pret")
        p.lines[:] = peephole(p.lines)
    return [fd.name for fd in fds]
