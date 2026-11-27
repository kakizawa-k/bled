"""BLEX 2 の口を書く道具 (Python の macro)。口の source = この道具を呼ぶ Python (mouths_*.py)。出力 = asm.py (rt/) の text → binary。
命令の定義 = rt/FORMAT_blex2.md。32 bit の符号なし整数だけの stack 機械・手続き (CALL / RET) は無い・飛びは label だけ。
この道具が足す物 = 変数の名前 (局所 32 個 + 溢れたら領域の word)・定数の置き場・式の組み立て・if / while・式の呼び出し・応答の組み立て。
口の判断は全部、この道具で書いた命令の列の中に在る (DB の側には入らない)。"""
from __future__ import annotations

import os
import sys

from bled.runtime import asm as BLEXASM  # noqa: E402

BIN2 = {"add": "add", "sub": "sub", "mul": "mul", "divu": "divu", "remu": "remu", "and": "and", "or": "or", "xor": "xor",
        "shl": "shl", "shru": "shru", "eq": "eq", "ltu": "ltu"}
NO_VAL = 0xFFFFFFFF      # RESC / REQ: 無い (NULL)
TOO_BIG = 0xFFFFFFFE     # RESC / REQ: cap を超える


class K:
    """定数 (data の中の byte 列)。.addr = 領域の番地 (asm の名前)・.n = 長さ"""
    def __init__(self, name, data):
        self.name, self.data = name, data
        self.n = len(data)

    def __repr__(self):
        return "K(%s,%r)" % (self.name, self.data[:20])


class Mouth:
    def __init__(self, name, mouth_id, region=0x4000):
        self.name, self.id, self.region = name, mouth_id, region
        self.lines = []
        self.consts = {}
        self.const_list = []
        self.bufs = []
        self.vars = {}
        self.nlocal = 0
        self.stmts = []         # [(式の番号, 引数の数)]
        self.nlabel = 0
        self.mem_vars = []
        self.src_lines = 0
        self.subs = {}
        self.sites = {}
        self.bufs.append(("argv", 8 * 16))
        self.argv = "argv"      # CALL の引数の表の番地 (式)。lib の手続きでは ctx の中 (bledlib.py)
        self.lib = None         # asm.LibInfo (共有の部品を呼ぶ口が持つ)
        self.proc_list = []     # 口の中の手続き [Proc] (呼ぶ側が先・呼ばれる側が後の順に並べる)
        self.equs = []          # [(名前, 数)] 口の頭に出す .equ (ctx の中の番地)

    # ---- 定数・領域・変数 ----
    def k(self, text) -> K:
        b = text if isinstance(text, bytes) else text.encode("utf-8")
        if b in self.consts:
            return self.consts[b]
        c = K("k%d" % len(self.const_list), b)
        self.consts[b] = c
        self.const_list.append(c)
        return c

    def buf(self, name, size):
        self.bufs.append((name, size))
        return name

    def var(self, name):
        if name in self.vars:
            return name
        if self.nlocal < 32:
            self.vars[name] = ("l", self.nlocal)
            self.nlocal += 1
        else:
            self.vars[name] = ("m", "mv_" + name)
            self.bufs.append(("mv_" + name, 4))
        return name

    def vars_(self, *names):
        for n in names:
            self.var(n)

    def stmt(self, no, nargs):
        if (no, nargs) not in self.stmts:
            self.stmts.append((no, nargs))

    def label(self, prefix="L"):
        self.nlabel += 1
        return "%s%d" % (prefix, self.nlabel)

    # ---- 命令の出力 ----
    def emit(self, line):
        self.lines.append(line)

    def put(self, label):
        self.lines.append(label + ":")

    def ex(self, x):
        """式 x の値を stack の上に積む。int = 定数・'$名' = 変数・'名' = asm の名前 (領域の番地)・K = 定数の番地・(op, ...) = 式"""
        if isinstance(x, bool):
            x = int(x)
        if isinstance(x, int):
            self.emit("push %d" % (x & 0xFFFFFFFF))
        elif isinstance(x, K):
            self.emit("push %s" % x.name)
        elif isinstance(x, str):
            if x.startswith("$"):
                kind, v = self.vars[x[1:]]
                if kind == "l":
                    self.emit("lget %d" % v)
                else:
                    self.emit("push %s" % v)
                    self.emit("ld32 0")
            else:
                self.emit("push %s" % x)
        else:
            op = x[0]
            a = x[1:]
            if op in BIN2:
                self.ex(a[0])
                self.ex(a[1])
                self.emit(op)
            elif op == "ne":
                self.ex(("eq", a[0], a[1]))
                self.emit("eqz")
            elif op == "geu":
                self.ex(("ltu", a[0], a[1]))
                self.emit("eqz")
            elif op == "gtu":
                self.ex(("ltu", a[1], a[0]))
            elif op == "leu":
                self.ex(("ltu", a[1], a[0]))
                self.emit("eqz")
            elif op == "not":
                self.ex(a[0])
                self.emit("eqz")
            elif op == "ld8":
                self.ex(a[0])
                self.emit("ld8 %d" % (a[1] if len(a) > 1 else 0))
            elif op == "ld32":
                self.ex(a[0])
                self.emit("ld32 %d" % (a[1] if len(a) > 1 else 0))
            elif op == "meq":
                self.ex(a[0]); self.ex(a[1]); self.ex(a[2])
                self.emit("meq")
            elif op == "or_":                          # 論理 or (0 / 1 にそろえる)
                self.ex(("ne", a[0], 0)); self.ex(("ne", a[1], 0)); self.emit("or")
            elif op == "and_":
                self.ex(("ne", a[0], 0)); self.ex(("ne", a[1], 0)); self.emit("and")
            else:
                raise ValueError(x)

    def set(self, name, x):
        kind, v = self.vars[name]
        if kind == "l":
            self.ex(x)
            self.emit("lset %d" % v)
        else:
            self.emit("push %s" % v)
            self.ex(x)
            self.emit("st32 0")

    def inc(self, name, x=1):
        self.set(name, ("add", "$" + name, x))

    def drop(self):
        self.emit("drop")

    # ---- 流れ ----
    def jmp(self, label):
        self.emit("jmp %s" % label)

    def if_(self, cond, then, els=None):
        """cond = 式 (0 でなければ then)。then / els = 引数なしの関数 (命令を出す)"""
        l_else, l_end = self.label("E"), self.label("N")
        self.ex(cond)
        self.emit("jz %s" % l_else)
        then()
        if els is not None and not self._terminal():
            self.jmp(l_end)
        self.put(l_else)
        if els is not None:
            els()
            self.put(l_end)

    def _terminal(self):
        l = self.lines[-1] if self.lines else ""
        return l.startswith("jmp ") or l in ("resp", "respdb", "pret")

    def pc_line(self, pc):
        """検証の誤りの pc (命令の列の先頭からの byte の位置) → asm の行 (調べる時用)"""
        pos = 0
        sizes = {"jmp": 3, "jz": 3, "jnz": 3, "push": 5, "lget": 2, "lset": 2, "ld8": 5, "ld32": 5, "st8": 5, "st32": 5, "req": 2, "call": 3}
        for l in self.lines:
            if l.endswith(":"):
                continue
            op = l.split()[0]
            if pos >= pc:
                return l
            pos += sizes.get(op, 1)
        return "(end)"

    def if_not(self, cond, then, els=None):
        self.if_(("not", cond), then, els)

    def while_(self, cond, body):
        l_top, l_end = self.label("W"), self.label("X")
        self.put(l_top)
        self.ex(cond)
        self.emit("jz %s" % l_end)
        body()
        self.jmp(l_top)
        self.put(l_end)

    def goto_if(self, cond, label):
        self.ex(cond)
        self.emit("jnz %s" % label)

    # ---- 要求・式・応答 ----
    def req(self, kind, dst, cap, lenvar):
        """REQ: 要求から領域の dst に最大 cap byte。無い・大きすぎる時は lenvar = 0 にして、有無を $lenvar_has に 0 / 1 で残す (has 変数は呼ぶ側が var で用意する)"""
        self.ex(dst)
        self.ex(cap)
        self.emit("req %d" % kind)
        self.emit("lset %d" % self.vars[lenvar][1]) if self.vars[lenvar][0] == "l" else self._store_top(lenvar)

    def _store_top(self, name):
        # stack の上の値を、領域の word に書く (ST32 は [addr val] の順なので、一時に局所を使えない時は SWAP)
        self.emit("push %s" % self.vars[name][1])
        self.emit("swap")
        self.emit("st32 0")

    def callc(self, no, args, status):
        """式 no を呼び、確定 (COMMIT) を同じ往復で送る (CALLC)。status 変数 = 0 なら、式も確定も成功"""
        self.call(no, args, status, op="callc")

    def call(self, no, args, status, op="call"):
        """式 no を呼ぶ。args = [(ptr, len), ...] (領域の中の文字列)。status 変数 = 0 なら成功"""
        self.stmt(no, len(args))
        n = len(args)
        if n:
            for i, (p, ln) in enumerate(args):
                self.ex(self.argv)
                self.ex(p)
                self.emit("st32 %d" % (8 * i))
                self.ex(self.argv)
                self.ex(ln)
                self.emit("st32 %d" % (8 * i + 4))
        self.ex(self.argv)
        self.emit("push %d" % n)
        self.emit("%s %d" % (op, no))
        self._store_top(status) if self.vars[status][0] == "m" else self.emit("lset %d" % self.vars[status][1])

    def txc(self, status):
        """確定 (COMMIT)。status 変数 = 0 なら確定した"""
        self.emit("txc")
        self._store_top(status) if self.vars[status][0] == "m" else self.emit("lset %d" % self.vars[status][1])

    def txr(self, status):
        self.emit("txr")
        self._store_top(status) if self.vars[status][0] == "m" else self.emit("lset %d" % self.vars[status][1])

    def col(self, i, dst, cap, lenvar):
        """RESC: 直前の式の結果の i 列目を dst に最大 cap byte。lenvar = 長さ (NULL / 列が無い / 大きすぎる = 0xFFFFFFFF / 0xFFFFFFFE のまま)"""
        self.ex(i)
        self.ex(dst)
        self.ex(cap)
        self.emit("resc")
        self.emit("lset %d" % self.vars[lenvar][1]) if self.vars[lenvar][0] == "l" else self._store_top(lenvar)

    def cpy(self, dst, src, n):
        self.ex(dst); self.ex(src); self.ex(n)
        self.emit("cpy")

    def resp(self, status, ptr, n):
        self.ex(status); self.ex(ptr); self.ex(n)
        self.emit("resp")

    # ---- 出力の組み立て: OUT 領域に、変数 o の位置から足していく ----
    def out_init(self, name="OUT", size=0x8000):
        self.buf(name, size)
        self.var("o")
        self.out_name, self.out_size = name, size
        self.set("o", 0)

    def put_const(self, c):
        k = c if isinstance(c, K) else self.k(c)
        self.cpy(("add", self.out_name, "$o"), k, k.n)
        self.inc("o", k.n)

    def put_mem(self, src, n):
        self.cpy(("add", self.out_name, "$o"), src, n)
        self.set("o", ("add", "$o", n))

    def put_col(self, i, tmp):
        """結果の i 列目を、出力に足す (NULL / 大きすぎる時は何も足さない)。tmp = 長さを受ける変数"""
        self.col(i, ("add", self.out_name, "$o"), ("sub", self.out_size, "$o"), tmp)
        self.if_(("ltu", "$" + tmp, TOO_BIG), lambda: self.inc("o", "$" + tmp))

    def resp_out(self, status):
        self.resp(status, self.out_name, "$o")


    # ---- 出力の流れ (複数): 領域の buffer と、長さの変数 ----
    def stream(self, name, size):
        self.buf(name, size)
        ov = "o_" + name
        self.var(ov)
        self.set(ov, 0)
        return Stream(self, name, size, ov)

    # ---- 手続き (CALL / RET が無いので、戻る先の番号を変数に置いて飛ぶ。本体は最後に出す) ----
    def sub(self, name, body):
        self.subs[name] = body
        self.sites.setdefault(name, [])
        self.var("ret_" + name)

    def callr(self, name):
        sites = self.sites[name]
        rid = len(sites) + 1
        lab = self.label("R_" + name + "_")
        sites.append(lab)
        self.set("ret_" + name, rid)
        self.jmp("S_" + name)
        self.put(lab)

    def finalize(self):
        """手続きの本体を出す。本体が別の手続きを呼ぶ (戻り先が増える) ので、増えなくなるまで本体を作り、最後に戻りの振り分けを足す"""
        bodies = {}
        changed = True
        while changed:
            changed = False
            for name, body in list(self.subs.items()):
                if name in bodies or not self.sites.get(name):
                    continue
                saved, self.lines = self.lines, []
                self.put("S_" + name)
                body()
                bodies[name] = self.lines
                self.lines = saved
                changed = True
        for name, lines in bodies.items():
            self.lines += lines
            sites = self.sites[name]
            for i, lab in enumerate(sites[:-1]):
                self.ex(("eq", "$ret_" + name, i + 1))
                self.emit("jnz %s" % lab)
            self.jmp(sites[-1])

    def eq_const(self, ptr, n, c):
        k = c if isinstance(c, K) else self.k(c)
        return ("and_", ("eq", n, k.n), ("meq", ptr, k, k.n))

    # ---- 手続き (BLEX 3: PROC / PCALL / PRET / LCALL) ----
    def defproc(self, name, nin, nout):
        """口の中の手続きを足す。戻り = Proc (中は main と同じ DSL。局所は手続きごとに 32 個・引数は stack の底から。`p.args(...)` で局所に取る)。
        呼ぶ側 (main か先に定義した手続き) → 呼ばれる側 の順に定義する (自分より前の手続きは呼べない = 検証 28)"""
        p = Proc(self, name, nin, nout)
        self.proc_list.append(p)
        return p

    def pcall(self, name, args=()):
        """同じ file の手続きを呼ぶ。args = 式 (nin 個・先頭の引数を先に積む)。戻り値は stack の上に nout 個 (呼ぶ側が take などで受ける)"""
        for a in args:
            self.ex(a)
        self.emit("pcall %s" % name)

    def lcall(self, name, args=()):
        """共有の部品 (lib) の手続きを呼ぶ。args = 式。戻り値は stack の上に nout 個"""
        for a in args:
            self.ex(a)
        self.emit("lcall %s" % name)

    def take(self, *names):
        """stack の上の値を、names (左が先に積まれた物 = 底に近い物) の局所 / 変数に取る (呼び出しの戻り値の受け)"""
        for n in reversed(names):
            kind, v = self.vars[n]
            if kind == "l":
                self.emit("lset %d" % v)
            else:
                self._store_top(n)

    # ---- 組み立て ----
    def text(self):
        out = [".id %d" % self.id]
        for n, v in self.equs:
            out.append(".equ %s %d" % (n, v))
        for no, n in self.stmts:
            out.append(".stmt %d %d" % (no, n))
        for c in self.const_list:
            out.append(".bytes %s %s" % (c.name, c.data.hex()))
        seen = set()
        for n, sz in self.bufs:
            if n in seen:
                continue
            seen.add(n)
            out.append(".buf %s %d" % (n, sz))
        out += self.lines
        for p in self.proc_list:
            out += p.text_lines()
        return "\n".join(out)

    def build(self):
        a = BLEXASM.Asm(self.text(), lib=self.lib)
        b, n = a.assemble()
        self.n_instr = n
        nrows = int.from_bytes(b[6:8], "little")
        self.n_code = len(b) - 56 - 4 * nrows - len(a.data)
        self.asm = a
        return b


class Proc(Mouth):
    """手続き 1 つ (口の中のも lib のも)。Mouth の DSL をそのまま使える (局所は 32 個まで・領域の変数は持てない)。
    定数 (k) は持ち主 (口か LibBuilder) の data に置く。buffer は持たない (口の領域の番地は、引数で受けるか、口の .equ の名前)。"""
    def __init__(self, owner, name, nin, nout):
        Mouth.__init__(self, name, owner.id)
        self.owner, self.pname, self.nin, self.nout = owner, name, nin, nout
        self.bufs = []
        self.argv = owner.argv

    def k(self, text):
        return self.owner.k(text)

    def stmt(self, no, nargs):
        self.owner.stmt(no, nargs)

    def var(self, name):
        if name in self.vars:
            return name
        if self.nlocal >= 32:
            raise ValueError("手続き %s の局所が 32 個を超えた (%s)" % (self.pname, name))
        self.vars[name] = ("l", self.nlocal)
        self.nlocal += 1
        return name

    def label(self, prefix="L"):
        self.nlabel += 1
        return "%s_%s%d" % (self.pname, prefix, self.nlabel)

    def args(self, *names):
        """手続きの頭: stack の引数 nin 個を、局所 names に取る (names[0] が最初の引数)"""
        assert len(names) == self.nin, (self.pname, names, self.nin)
        for n in names:
            self.var(n)
        for n in reversed(names):
            self.emit("lset %d" % self.vars[n][1])

    def ret(self, *xs):
        """戻り値 xs (式 nout 個) を積んで PRET"""
        assert len(xs) == self.nout, (self.pname, xs, self.nout)
        for x in xs:
            self.ex(x)
        self.emit("pret")

    def text_lines(self):
        return ["%s: proc %d %d" % (self.pname, self.nin, self.nout)] + self.lines


class LibBuilder:
    """共有の部品 (lib) の source。main (終わるだけ) + 手続き (定義の順 = libproc の番号)。data は定数だけ (領域の 0 番地から)"""
    def __init__(self, mouth_id=0xF0000001):
        self.id = mouth_id
        self.consts, self.const_list, self.stmts = {}, [], []
        self.procs = []
        self.argv = None

    def k(self, text):
        b = text if isinstance(text, bytes) else text.encode("utf-8")
        if b in self.consts:
            return self.consts[b]
        c = K("k%d" % len(self.const_list), b)
        self.consts[b] = c
        self.const_list.append(c)
        return c

    def stmt(self, no, nargs):
        if (no, nargs) not in self.stmts:
            self.stmts.append((no, nargs))

    def defproc(self, name, nin, nout):
        p = Proc(self, name, nin, nout)
        p.argv = self.argv
        self.procs.append(p)
        return p

    def text(self):
        out = [".id %d" % self.id]
        for no, n in self.stmts:
            out.append(".stmt %d %d" % (no, n))
        for c in self.const_list:
            out.append(".bytes %s %s" % (c.name, c.data.hex()))
        out += ["main: push 200", "push 0", "push 0", "resp"]
        for p in self.procs:
            out += p.text_lines()
        return "\n".join(out)

    def build(self):
        """戻り = (binary, LibInfo)"""
        b, info, a = BLEXASM.assemble_lib(self.text(), mouth_id=self.id)
        self.asm = a
        return b, info


class Stream:
    """出力の流れ: put_const / put_mem / put_col で足す。長さ = 変数 o_<name>"""
    def __init__(self, m, name, size, ov):
        self.m, self.name, self.size, self.ov = m, name, size, ov

    @property
    def len(self):
        return "$" + self.ov

    def reset(self):
        self.m.set(self.ov, 0)

    def const(self, c):
        m = self.m
        k = c if isinstance(c, K) else m.k(c)
        m.cpy(("add", self.name, "$" + self.ov), k, k.n)
        m.inc(self.ov, k.n)

    def mem(self, src, n):
        m = self.m
        m.cpy(("add", self.name, "$" + self.ov), src, n)
        m.set(self.ov, ("add", "$" + self.ov, n))

    def col(self, i, tmp):
        m = self.m
        m.col(i, ("add", self.name, "$" + self.ov), ("sub", self.size, "$" + self.ov), tmp)
        m.if_(("ltu", "$" + tmp, TOO_BIG), lambda: m.inc(self.ov, "$" + tmp))

    def req(self, kind, tmp):
        m = self.m
        m.req(kind, ("add", self.name, "$" + self.ov), ("sub", self.size, "$" + self.ov), tmp)
        m.if_(("ltu", "$" + tmp, TOO_BIG), lambda: m.inc(self.ov, "$" + tmp))

    def byte(self, v):
        m = self.m
        m.emit("push %s" % self.name)
        m.ex("$" + self.ov)
        m.emit("add")
        m.ex(v)
        m.emit("st8 0")
        m.inc(self.ov)
