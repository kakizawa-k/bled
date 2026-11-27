"""rvlib_meth.py -- : method の束ね (m_*) と、その下請け。lib_rt.wat の v_method / rt_str_method / rt_list_method / rt_dict_method の
うち 42 操作が使う 15 個だけを BLEX 3 の手続きに移した物 (仕様 = lib_rt.wat・tp/wat.py の methods_wat()・tp/lower.py の METHODS)。

足した手続き (名前の一覧・全部で 19)
  root (SIGS.txt の署名 nin 2 / nout 1 = (o, args_list) -> value):
    m_get m_items m_append m_pop m_clear m_setdefault m_count m_encode m_endswith m_removesuffix m_replace m_lower m_split m_strip m_isoformat
  内部 (`rm_` で始まる。A1 の `rt_*` と取り合わない):
    rm_dfind rm_starts_one rm_ws_len rm_ws_back

A1 (rvlib_core.py) に頼る手続き (ABI_NOTES.md の A1 の節に載った物だけ):
  rt_raise rt_thr rt_alloc rt_mk_seq rt_dfind rt_ival rt_norm_idx rt_u8count rt_u8clen rt_find_pos rt_sb_begin rt_sb_c rt_sb_put rt_sb_end
  v_str v_list v_push v_dset v_int v_eq (v_eq は 0 / 1 を返す・handle ではない)

WAT との違い (意図した物。NOTES_A2.md にも書く):
  - m_clear: SET の clear を WAT は AttributeError にする (v_method が SET の mid 58 を通さない = WAT の穴)。ここは Python と同じに len = 0 にする。
  - m_lower: WAT は ASCII だけ変換する (非 ASCII は byte のまま)。ここは Latin-1 の大文字・全角英大文字を Python と同じに変換し、
    大小文字を持つ (または判らない) 範囲の文字は rt_raise(9) で止める (黙って違う値を返さない)。
  - m_encode: WAT は str をそのまま返す (bytes 型が無い)。非 ASCII を含む時は len が byte 数と食い違うので rt_raise(9)。
  - 空白の集合に U+1680・U+205F を足した (Python の str.isspace と同じにする)。
"""
from __future__ import annotations

import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

from bled.lib.rvabi import NONE, FALSE, TRUE  # noqa: E402

NEG1 = 0xFFFFFFFF
# str.lower() で変わらない code point の範囲 (閉区間)。ここに無く、変わる 2 組 (U+00C0..U+00DE の U+00D7 以外・U+FF21..U+FF3A) でもない文字は exc 9 で止める。
# 日本語の文章に出る物 (かな・漢字・記号・全角・絵文字・ハングル・結合文字・ラテン補助の小文字) と、大小文字の無い文字体系を入れた
NOCASE = [(0x80, 0xBF), (0xD7, 0xD7), (0xDF, 0xFF), (0x250, 0x36F), (0x590, 0xFFF), (0x2000, 0x20FF), (0x2100, 0x2125), (0x2190, 0x24B5),
          (0x24D0, 0x2BFF), (0x3000, 0xA63F), (0xAC00, 0xFFFF), (0x1F000, 0x10FFFF)]


# ───── 式の小物 (DSL の式を返す) ─────
def tg(h):
    return ("ld32", h, 0)


def ln(h):
    return ("ld32", h, 4)


def sptr(h):
    return ("ld32", h, 8)


def b8(base, i):
    return ("ld8", ("add", base, i))


def at(arr, i):
    """handle の配列 arr の i 番目 (arr = 配列の先頭の番地の式)"""
    return ("ld32", ("add", arr, ("shl", i, 2)), 0)


def bool_of(x):
    """0 / 1 の式 → FALSE / TRUE の handle (FALSE = LIBL+80・TRUE = LIBL+96)"""
    return ("add", "LIBL+80", ("mul", x, 16))


def inr(c, lo, hi):
    return ("and_", ("geu", c, lo), ("leu", c, hi))


def eq_(a, b):
    return ("eq", a, b)


def or_all(*xs):
    r = xs[0]
    for x in xs[1:]:
        r = ("or_", r, x)
    return r


def and_all(*xs):
    r = xs[0]
    for x in xs[1:]:
        r = ("and_", r, x)
    return r


def stw(p, addr, val, off=0):
    p.ex(addr)
    p.ex(val)
    p.emit("st32 %d" % off)


def _proc(L, name, nin, nout, *args):
    p = L.defproc(name, nin, nout)
    if nin:
        p.args(*args)
    return p


def throw(p, t):
    """例外 t を立てて NONE を返す (WAT の rt_thr)"""
    p.pcall("rt_thr", [t])
    p.emit("pret")


def arg(p, var, args, i):
    """var = args の i 番目 (無ければ 0)"""
    p.set(var, 0)
    p.if_(("ltu", i, ln(args)), lambda: p.set(var, ("ld32", ("add", ("ld32", args, 12), ("shl", i, 2)), 0)))


def isint(h):
    """INT か BOOL (WAT の rt_is_intlike)"""
    return or_all(eq_(tg(h), 3), eq_(tg(h), 2))


def add(L):
    # ───────────────────────── 下請け ─────────────────────────
    # rm_dfind(d, k) -> key の位置 (無ければ 0xFFFFFFFF)。STR の key は byte 比べ (速い道)・それ以外は A1 の rt_dfind
    p = _proc(L, "rm_dfind", 2, 1, "d", "k")
    p.vars_("n", "i", "karr", "key", "kl", "kp")

    def dfind_str():
        p.set("n", ln("$d"))
        p.set("i", 0)
        p.set("karr", ("ld32", "$d", 12))
        p.set("kl", ln("$k"))
        p.set("kp", sptr("$k"))

        def body():
            p.set("key", at("$karr", "$i"))
            p.if_(("and_", eq_(tg("$key"), 5), eq_(ln("$key"), "$kl")),
                  lambda: p.if_(("meq", sptr("$key"), "$kp", "$kl"), lambda: p.ret("$i")))
            p.inc("i")
        p.while_(("ltu", "$i", "$n"), body)
        p.ret(NEG1)
    p.if_(eq_(tg("$k"), 5), dfind_str)
    p.pcall("rt_dfind", ["$d", "$k"])
    p.emit("pret")

    # rm_starts_one(o, x, end) -> 0 / 1 (end = 0: startswith・1: endswith。o・x は STR)
    p = _proc(L, "rm_starts_one", 3, 1, "o", "x", "end")
    p.vars_("n", "xn")
    p.set("n", ln("$o"))
    p.set("xn", ln("$x"))
    p.if_(("gtu", "$xn", "$n"), lambda: p.ret(0))
    p.if_("$end", lambda: p.ret(("meq", ("add", sptr("$o"), ("sub", "$n", "$xn")), sptr("$x"), "$xn")))
    p.ret(("meq", sptr("$o"), sptr("$x"), "$xn"))

    # rm_ws_len(p, i, n) -> 位置 i の空白 1 文字の byte 数 (無ければ 0)。lib_rt の rt_ws_len + U+1680・U+205F (Python の isspace と同じ)
    p = _proc(L, "rm_ws_len", 3, 1, "p", "i", "n")
    p.vars_("c", "c1", "c2")
    p.if_(("geu", "$i", "$n"), lambda: p.ret(0))
    p.set("c", b8("$p", "$i"))
    p.if_(or_all(inr(("sub", "$c", 9), 0, 4), eq_("$c", 32), inr(("sub", "$c", 28), 0, 3)), lambda: p.ret(1))
    p.set("c1", 0)
    p.set("c2", 0)
    p.if_(("ltu", ("add", "$i", 1), "$n"), lambda: p.set("c1", b8("$p", ("add", "$i", 1))))
    p.if_(("ltu", ("add", "$i", 2), "$n"), lambda: p.set("c2", b8("$p", ("add", "$i", 2))))
    p.if_(and_all(eq_("$c", 0xC2), or_all(eq_("$c1", 0x85), eq_("$c1", 0xA0))), lambda: p.ret(2))
    p.if_(and_all(eq_("$c", 0xE3), eq_("$c1", 0x80), eq_("$c2", 0x80)), lambda: p.ret(3))
    p.if_(and_all(eq_("$c", 0xE2), eq_("$c1", 0x80),
                  or_all(inr(("sub", "$c2", 0x80), 0, 10), eq_("$c2", 0xA8), eq_("$c2", 0xA9), eq_("$c2", 0xAF))), lambda: p.ret(3))
    p.if_(and_all(eq_("$c", 0xE1), eq_("$c1", 0x9A), eq_("$c2", 0x80)), lambda: p.ret(3))        # U+1680
    p.if_(and_all(eq_("$c", 0xE2), eq_("$c1", 0x81), eq_("$c2", 0x9F)), lambda: p.ret(3))        # U+205F
    p.ret(0)

    # rm_ws_back(p, e, lo) -> e の手前で終わる空白 1 文字の byte 数 (lo より前には行かない・無ければ 0)
    p = _proc(L, "rm_ws_back", 3, 1, "p", "e", "lo")
    p.vars_("j", "l")
    p.if_(("leu", "$e", "$lo"), lambda: p.ret(0))
    p.set("j", ("sub", "$e", 1))
    p.while_(("and_", ("gtu", "$j", "$lo"), ("eq", ("and", b8("$p", "$j"), 0xC0), 0x80)), lambda: p.set("j", ("sub", "$j", 1)))
    p.pcall("rm_ws_len", ["$p", "$j", "$e"])
    p.take("l")
    p.if_(("eq", ("add", "$j", "$l"), "$e"), lambda: p.ret("$l"))
    p.ret(0)

    # ───────────────────────── m_* (root) ─────────────────────────
    # m_get(o, args): dict.get(key[, default])
    p = _proc(L, "m_get", 2, 1, "o", "args")
    p.vars_("a", "b", "i")
    p.if_(("ne", tg("$o"), 7), lambda: throw(p, 7))
    arg(p, "a", "$args", 0)
    p.if_(("eq", "$a", 0), lambda: throw(p, 4))
    p.pcall("rm_dfind", ["$o", "$a"])
    p.take("i")
    p.if_(("ne", "$i", NEG1), lambda: p.ret(at(("ld32", "$o", 16), "$i")))
    arg(p, "b", "$args", 1)
    p.if_("$b", lambda: p.ret("$b"))
    p.ret(NONE)

    # m_items(o, args): dict.items() -> list of [key, value]
    p = _proc(L, "m_items", 2, 1, "o", "args")
    p.vars_("n", "r", "i", "pr", "ra")
    p.if_(("ne", tg("$o"), 7), lambda: throw(p, 7))
    p.set("n", ln("$o"))
    p.pcall("rt_mk_seq", [6, "$n"])
    p.take("r")
    p.set("ra", ("ld32", "$r", 12))
    p.set("i", 0)

    def body():
        p.pcall("rt_mk_seq", [6, 2])
        p.take("pr")
        stw(p, ("ld32", "$pr", 12), at(("ld32", "$o", 12), "$i"), 0)
        stw(p, ("ld32", "$pr", 12), at(("ld32", "$o", 16), "$i"), 4)
        stw(p, "$pr", 2, 4)
        stw(p, ("add", "$ra", ("shl", "$i", 2)), "$pr")
        p.inc("i")
    p.while_(("ltu", "$i", "$n"), body)
    stw(p, "$r", "$n", 4)
    p.ret("$r")

    # m_append(o, args): list.append(x)
    p = _proc(L, "m_append", 2, 1, "o", "args")
    p.vars_("a")
    p.if_(("ne", tg("$o"), 6), lambda: throw(p, 7))
    arg(p, "a", "$args", 0)
    p.if_(("eq", "$a", 0), lambda: throw(p, 4))
    p.pcall("v_push", ["$o", "$a"])
    p.ret(NONE)

    # m_pop(o, args): list.pop([i]) / dict.pop(key[, default])
    p = _proc(L, "m_pop", 2, 1, "o", "args")
    p.vars_("t", "n", "i", "a", "b", "arr", "x", "j", "nk", "vals")
    p.set("t", tg("$o"))
    arg(p, "a", "$args", 0)

    def list_pop():
        # 検査の順は Python と同じ (添字の型 → 空 → 範囲)。WAT は空を先に見る (空の list に非 int の添字の時だけ違う)
        p.set("n", ln("$o"))
        p.if_("$a", lambda: p.if_(("not", isint("$a")), lambda: throw(p, 4)))
        p.if_(("eq", "$n", 0), lambda: throw(p, 3))
        p.set("i", ("sub", "$n", 1))

        def with_idx():
            p.pcall("rt_norm_idx", ["$a", "$n"])
            p.take("i")
            p.if_(("eq", "$i", NEG1), lambda: throw(p, 3))
        p.if_("$a", with_idx)
        p.set("arr", ("ld32", "$o", 12))
        p.set("x", at("$arr", "$i"))
        p.set("j", "$i")

        def shift():                  # 重なる範囲の写しなので cpy は使わない (cpy は重なりが未定義)
            stw(p, ("add", "$arr", ("shl", "$j", 2)), at("$arr", ("add", "$j", 1)))
            p.inc("j")
        p.while_(("ltu", ("add", "$j", 1), "$n"), shift)
        stw(p, "$o", ("sub", "$n", 1), 4)
        p.ret("$x")

    def dict_pop():
        p.if_(("eq", "$a", 0), lambda: throw(p, 4))
        p.pcall("rm_dfind", ["$o", "$a"])
        p.take("i")

        def miss():
            arg(p, "b", "$args", 1)
            p.if_("$b", lambda: p.ret("$b"))
            p.pcall("rt_raise", [2, "$a"])
            p.ret(NONE)
        p.if_(("eq", "$i", NEG1), miss)
        p.set("vals", ("ld32", "$o", 16))
        p.set("x", at("$vals", "$i"))
        # i 番目を除く。key の配列は新しく作る (行の dict と key の配列を共有していても壊さない)
        p.set("n", ln("$o"))
        # 新しい key の配列は cap の大きさで作る (後で追加しても溢れない。WAT の rt_ddel_at は n + 1 個分しか取らず、cap が大きいと溢れる穴)
        p.pcall("rt_alloc", [("add", ("shl", ("ld32", "$o", 8), 2), 4)])
        p.take("nk")
        p.set("j", 0)

        def copy_k():
            stw(p, ("add", "$nk", ("shl", "$j", 2)), at(("ld32", "$o", 12), "$j"))
            p.inc("j")
        p.while_(("ltu", "$j", "$n"), copy_k)
        p.set("j", "$i")

        def shift():
            stw(p, ("add", "$nk", ("shl", "$j", 2)), at("$nk", ("add", "$j", 1)))
            stw(p, ("add", "$vals", ("shl", "$j", 2)), at("$vals", ("add", "$j", 1)))
            p.inc("j")
        p.while_(("ltu", ("add", "$j", 1), "$n"), shift)
        stw(p, "$o", "$nk", 12)
        stw(p, "$o", ("sub", "$n", 1), 4)
        p.ret("$x")
    p.if_(eq_("$t", 6), list_pop)
    p.if_(eq_("$t", 7), dict_pop)
    throw(p, 7)

    # m_clear(o, args): list / dict / set の clear (SET は WAT が AttributeError にする穴。Python に合わせて空にする)
    p = _proc(L, "m_clear", 2, 1, "o", "args")
    p.vars_("t")
    p.set("t", tg("$o"))
    p.if_(or_all(eq_("$t", 6), eq_("$t", 10)), lambda: (stw(p, "$o", 0, 4), p.ret(NONE)))
    # DICT: len = 0・cap = 0 (key の配列を共有していても、次の追加で作り直す = 共有の配列を壊さない)
    p.if_(eq_("$t", 7), lambda: (stw(p, "$o", 0, 4), stw(p, "$o", 0, 8), p.ret(NONE)))
    throw(p, 7)

    # m_setdefault(o, args): dict.setdefault(key[, default])
    p = _proc(L, "m_setdefault", 2, 1, "o", "args")
    p.vars_("a", "b", "i", "x")
    p.if_(("ne", tg("$o"), 7), lambda: throw(p, 7))
    arg(p, "a", "$args", 0)
    p.if_(("eq", "$a", 0), lambda: throw(p, 4))
    p.pcall("rm_dfind", ["$o", "$a"])
    p.take("i")
    p.if_(("ne", "$i", NEG1), lambda: p.ret(at(("ld32", "$o", 16), "$i")))
    arg(p, "b", "$args", 1)
    p.set("x", NONE)
    p.if_("$b", lambda: p.set("x", "$b"))
    p.pcall("v_dset", ["$o", "$a", "$x"])
    p.ret("$x")

    # m_count(o, args): str.count(sub) / list.count(x)
    p = _proc(L, "m_count", 2, 1, "o", "args")
    p.vars_("t", "a", "p", "n", "an", "st", "c", "j", "i", "arr")
    p.set("t", tg("$o"))
    arg(p, "a", "$args", 0)

    def str_count():
        p.if_(("eq", "$a", 0), lambda: throw(p, 4))
        p.if_(("ne", tg("$a"), 5), lambda: throw(p, 4))
        p.set("p", sptr("$o"))
        p.set("n", ln("$o"))
        p.set("an", ln("$a"))

        def empty():
            p.pcall("rt_u8count", ["$p", "$n"])
            p.take("c")
            p.pcall("v_int", [("add", "$c", 1)])
            p.emit("pret")
        p.if_(("eq", "$an", 0), empty)
        p.set("st", 0)
        p.set("c", 0)
        lab_top, lab_end = p.label("CT"), p.label("CE")
        p.put(lab_top)
        p.pcall("rt_find_pos", ["$p", "$n", sptr("$a"), "$an", "$st"])
        p.take("j")
        p.ex(("eq", "$j", NEG1))
        p.emit("jnz %s" % lab_end)
        p.inc("c")
        p.set("st", ("add", "$j", "$an"))
        p.jmp(lab_top)
        p.put(lab_end)
        p.pcall("v_int", ["$c"])
        p.emit("pret")

    def list_count():
        p.if_(("eq", "$a", 0), lambda: throw(p, 4))
        p.set("n", ln("$o"))
        p.set("arr", ("ld32", "$o", 12))
        p.set("i", 0)
        p.set("c", 0)

        def body():
            p.pcall("v_eq", [at("$arr", "$i"), "$a"])          # v_eq は 0 / 1 → そのまま足す
            p.emit("lget %d" % p.vars["c"][1])
            p.emit("add")
            p.emit("lset %d" % p.vars["c"][1])
            p.inc("i")
        p.while_(("ltu", "$i", "$n"), body)
        p.pcall("v_int", ["$c"])
        p.emit("pret")
    p.if_(eq_("$t", 5), str_count)
    p.if_(eq_("$t", 6), list_count)
    throw(p, 7)

    # m_encode(o, args): str.encode(...)。bytes 型が無いので str をそのまま返す (ASCII だけ。非 ASCII は len が byte 数と食い違うので 9)
    p = _proc(L, "m_encode", 2, 1, "o", "args")
    p.vars_("i", "n", "q")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    p.set("n", ln("$o"))
    p.set("q", sptr("$o"))
    p.set("i", 0)

    def body():
        def bad():
            p.pcall("rt_raise", [9, NONE])
            p.ret(NONE)
        p.if_(("geu", b8("$q", "$i"), 0x80), bad)
        p.inc("i")
    p.while_(("ltu", "$i", "$n"), body)
    p.ret("$o")

    # rv_utf8len(o) -> INT : len(o.encode("utf-8")) の専用の形 (bytes 型が無いので、emitter が `len(x.encode(..))` をこの 1 回の呼びに畳む為)。
    # STR の byte 列は UTF-8 そのものなので byte 数 = +4 の長さ。STR 以外は encode が無い = exc 7
    p = _proc(L, "rv_utf8len", 1, 1, "o")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    p.pcall("v_int", [ln("$o")])
    p.emit("pret")

    # m_endswith(o, args): str.endswith(str | list of str)
    p = _proc(L, "m_endswith", 2, 1, "o", "args")
    p.vars_("x", "t", "n", "i", "y", "arr")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    arg(p, "x", "$args", 0)
    p.if_(("eq", "$x", 0), lambda: throw(p, 4))
    p.set("t", tg("$x"))

    def one():
        p.pcall("rm_starts_one", ["$o", "$x", 1])
        p.take("n")
        p.ret(bool_of(("ne", "$n", 0)))
    p.if_(eq_("$t", 5), one)

    def many():
        p.set("n", ln("$x"))
        p.set("arr", ("ld32", "$x", 12))
        p.set("i", 0)
        lab_no = p.label("EN")      # 一致が 1 つでも在れば TRUE

        def body():
            p.set("y", at("$arr", "$i"))
            p.if_(("ne", tg("$y"), 5), lambda: throw(p, 4))
            p.pcall("rm_starts_one", ["$o", "$y", 1])
            p.emit("jz %s" % lab_no)
            p.ret(TRUE)
            p.put(lab_no)
            p.inc("i")
        p.while_(("ltu", "$i", "$n"), body)
        p.ret(FALSE)
    p.if_(eq_("$t", 6), many)
    throw(p, 4)

    # m_removesuffix(o, args): str.removesuffix(suffix)
    p = _proc(L, "m_removesuffix", 2, 1, "o", "args")
    p.vars_("a", "n", "an", "s")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    arg(p, "a", "$args", 0)
    p.if_(("eq", "$a", 0), lambda: throw(p, 4))
    p.if_(("ne", tg("$a"), 5), lambda: throw(p, 4))
    p.set("n", ln("$o"))
    p.set("an", ln("$a"))
    p.if_(("eq", "$an", 0), lambda: p.ret("$o"))
    p.pcall("rm_starts_one", ["$o", "$a", 1])
    p.take("s")
    p.if_("$s", lambda: (p.pcall("v_str", [sptr("$o"), ("sub", "$n", "$an")]), p.emit("pret")))
    p.ret("$o")

    # m_replace(o, args): str.replace(old, new[, count])
    p = _proc(L, "m_replace", 2, 1, "o", "args")
    p.vars_("a", "b", "c", "p", "n", "an", "bn", "ap", "bp", "mx", "cnt", "st", "j", "s", "i", "cl", "go")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    arg(p, "a", "$args", 0)
    arg(p, "b", "$args", 1)
    p.if_(("eq", "$b", 0), lambda: throw(p, 4))
    p.if_(("or_", ("ne", tg("$a"), 5), ("ne", tg("$b"), 5)), lambda: throw(p, 4))
    p.set("p", sptr("$o"))
    p.set("n", ln("$o"))
    p.set("an", ln("$a"))
    p.set("bn", ln("$b"))
    p.set("ap", sptr("$a"))
    p.set("bp", sptr("$b"))
    p.set("mx", NEG1)
    arg(p, "c", "$args", 2)

    def has_count():
        p.if_(("not", isint("$c")), lambda: throw(p, 4))
        p.pcall("rt_ival", ["$c"])
        p.take("mx")
    p.if_("$c", has_count)
    p.set("cnt", 0)
    more = ("or_", ("shru", "$mx", 31), ("ltu", "$cnt", "$mx"))        # まだ置き換えてよいか (count が負 = 無制限・または cnt < count)
    p.pcall("rt_sb_begin", [])
    p.take("s")
    p.set("go", 1)

    def empty_old():
        # 空の old: 各文字の前と末尾に new を入れる (最大 count 回)
        p.set("i", 0)

        def step():
            p.pcall("rt_sb_put", ["$bp", "$bn"])
            p.inc("cnt")

            def put_char():
                p.pcall("rt_u8clen", ["$p", "$i", "$n"])
                p.take("cl")
                p.pcall("rt_sb_put", [("add", "$p", "$i"), "$cl"])
                p.set("i", ("add", "$i", "$cl"))
            p.if_(("ltu", "$i", "$n"), put_char, lambda: p.set("go", 0))
        p.while_(("and_", "$go", more), step)
        p.pcall("rt_sb_put", [("add", "$p", "$i"), ("sub", "$n", "$i")])
        p.pcall("rt_sb_end", ["$s", 5])
        p.emit("pret")

    def nonempty_old():
        p.set("st", 0)

        def step():
            p.pcall("rt_find_pos", ["$p", "$n", "$ap", "$an", "$st"])
            p.take("j")

            def hit():
                p.pcall("rt_sb_put", [("add", "$p", "$st"), ("sub", "$j", "$st")])
                p.pcall("rt_sb_put", ["$bp", "$bn"])
                p.set("st", ("add", "$j", "$an"))
                p.inc("cnt")
            p.if_(("ne", "$j", NEG1), hit, lambda: p.set("go", 0))
        p.while_(("and_", "$go", more), step)
        p.if_(("eq", "$cnt", 0), lambda: p.ret("$o"))              # 一致が無い = 元の str のまま
        p.pcall("rt_sb_put", [("add", "$p", "$st"), ("sub", "$n", "$st")])
        p.pcall("rt_sb_end", ["$s", 5])
        p.emit("pret")
    p.if_(("eq", "$an", 0), empty_old)
    nonempty_old()

    # m_lower(o, args): str.lower()。ASCII・Latin-1・全角英字は Python と同じ。大小文字を持つ (か判らない) 範囲の文字は 9 で止める
    # 「lower で変わらない」code point の範囲の表 (lib の data) を引く。変わる物は 2 つだけ: U+00C0..U+00DE (U+00D7 を除く)・U+FF21..U+FF3A (どちらも +0x20)
    tab = L.k(b"".join(struct.pack("<II", lo, hi) for lo, hi in NOCASE))
    p = _proc(L, "m_lower", 2, 1, "o", "args")
    p.vars_("n", "q", "s", "i", "c", "l", "cp", "k", "ok", "mp")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    p.set("n", ln("$o"))
    p.set("q", sptr("$o"))
    p.pcall("rt_sb_begin", [])
    p.take("s")
    p.set("i", 0)

    def put(x):
        p.pcall("rt_sb_c", [x])

    def one_char():
        p.set("c", b8("$q", "$i"))

        def ascii_():
            p.if_(inr(("sub", "$c", 65), 0, 25), lambda: p.set("c", ("add", "$c", 32)))
            put("$c")
            p.inc("i")

        def multi():
            p.pcall("rt_u8clen", ["$q", "$i", "$n"])
            p.take("l")
            # code point を読む
            p.set("cp", ("and", "$c", ("shru", 0x7F, "$l")))
            p.set("k", 1)
            p.while_(("ltu", "$k", "$l"), lambda: (p.set("cp", ("or", ("shl", "$cp", 6), ("and", b8("$q", ("add", "$i", "$k")), 0x3F))), p.inc("k")))
            p.set("ok", 0)
            p.set("mp", 0)
            # 変わる物 (+0x20)
            p.if_(or_all(and_all(inr("$cp", 0xC0, 0xDE), ("ne", "$cp", 0xD7)), inr("$cp", 0xFF21, 0xFF3A)),
                  lambda: (p.set("ok", 1), p.set("mp", 1), p.set("cp", ("add", "$cp", 0x20))))
            # 変わらない物 (範囲の表)
            p.set("k", 0)

            def scan():
                row = ("add", tab, ("shl", "$k", 3))
                p.if_(inr("$cp", ("ld32", row, 0), ("ld32", row, 4)), lambda: p.set("ok", 1))
                p.inc("k")
            p.while_(("and_", ("eq", "$ok", 0), ("ltu", "$k", len(NOCASE))), scan)
            p.if_(("eq", "$ok", 0), lambda: (p.pcall("rt_raise", [9, NONE]), p.ret(NONE)))

            def mapped():
                def two():
                    put(("or", 0xC0, ("shru", "$cp", 6)))
                    put(("or", 0x80, ("and", "$cp", 0x3F)))

                def three():
                    put(("or", 0xE0, ("shru", "$cp", 12)))
                    put(("or", 0x80, ("and", ("shru", "$cp", 6), 0x3F)))
                    put(("or", 0x80, ("and", "$cp", 0x3F)))
                p.if_(("eq", "$l", 2), two, three)

            def raw():
                p.set("k", 0)
                p.while_(("ltu", "$k", "$l"), lambda: (put(b8("$q", ("add", "$i", "$k"))), p.inc("k")))
            p.if_("$mp", mapped, raw)
            p.set("i", ("add", "$i", "$l"))
        p.if_(("ltu", "$c", 0x80), ascii_, multi)
    p.while_(("ltu", "$i", "$n"), one_char)
    p.pcall("rt_sb_end", ["$s", 5])
    p.emit("pret")

    # m_split(o, args): str.split([sep[, maxsplit]])
    p = _proc(L, "m_split", 2, 1, "o", "args")
    p.vars_("p", "n", "i", "j", "r", "sep", "sp", "sn", "mx", "cnt", "k", "st", "m", "go", "sk", "t")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    p.set("p", sptr("$o"))
    p.set("n", ln("$o"))
    arg(p, "sep", "$args", 0)
    p.set("mx", NEG1)
    arg(p, "m", "$args", 1)

    def has_max():
        p.if_(("not", isint("$m")), lambda: throw(p, 4))
        p.pcall("rt_ival", ["$m"])
        p.take("mx")
    p.if_("$m", has_max)
    p.pcall("v_list", [])
    p.take("r")
    p.set("cnt", 0)
    p.set("i", 0)
    limit_reached = ("and_", ("eq", ("shru", "$mx", 31), 0), ("geu", "$cnt", "$mx"))

    def push_str(start, length):
        p.pcall("v_str", [start, length])
        p.take("t")
        p.pcall("v_push", ["$r", "$t"])

    def ws_split():
        p.set("go", 1)

        def outer():
            p.set("sk", 1)

            def skip():
                p.pcall("rm_ws_len", ["$p", "$i", "$n"])
                p.take("k")
                p.if_("$k", lambda: p.set("i", ("add", "$i", "$k")), lambda: p.set("sk", 0))
            p.while_("$sk", skip)

            def token():
                p.if_(limit_reached, lambda: (push_str(("add", "$p", "$i"), ("sub", "$n", "$i")), p.ret("$r")))
                p.set("st", "$i")
                p.set("sk", 1)

                def scan():
                    p.pcall("rm_ws_len", ["$p", "$i", "$n"])
                    p.take("k")
                    p.if_("$k", lambda: p.set("sk", 0), lambda: p.inc("i"))
                    p.if_(("geu", "$i", "$n"), lambda: p.set("sk", 0))
                p.while_("$sk", scan)
                push_str(("add", "$p", "$st"), ("sub", "$i", "$st"))
                p.inc("cnt")
            p.if_(("ltu", "$i", "$n"), token, lambda: p.set("go", 0))
        p.while_("$go", outer)
        p.ret("$r")
    p.set("go", ("eq", "$sep", 0))
    p.if_(("ne", "$sep", 0), lambda: p.set("go", eq_(tg("$sep"), 1)))
    p.if_("$go", ws_split)
    p.if_(("ne", tg("$sep"), 5), lambda: throw(p, 4))
    p.set("sp", sptr("$sep"))
    p.set("sn", ln("$sep"))
    p.if_(("eq", "$sn", 0), lambda: throw(p, 5))
    p.set("st", 0)
    p.set("go", 1)

    def sep_loop():
        def step():
            p.pcall("rt_find_pos", ["$p", "$n", "$sp", "$sn", "$st"])
            p.take("j")

            def hit():
                push_str(("add", "$p", "$st"), ("sub", "$j", "$st"))
                p.set("st", ("add", "$j", "$sn"))
                p.inc("cnt")
            p.if_(("ne", "$j", NEG1), hit, lambda: p.set("go", 0))
        p.if_(("not", limit_reached), step, lambda: p.set("go", 0))
    p.while_("$go", sep_loop)
    push_str(("add", "$p", "$st"), ("sub", "$n", "$st"))
    p.ret("$r")

    # m_strip(o, args): str.strip([chars])
    p = _proc(L, "m_strip", 2, 1, "o", "args")
    p.vars_("p", "n", "i", "e", "a", "cp", "cn", "chars", "k", "j", "cl", "go")
    p.if_(("ne", tg("$o"), 5), lambda: throw(p, 7))
    p.set("p", sptr("$o"))
    p.set("n", ln("$o"))
    p.set("e", "$n")
    p.set("i", 0)
    p.set("chars", 0)
    arg(p, "a", "$args", 0)

    def with_chars():
        p.if_(("ne", tg("$a"), 5), lambda: throw(p, 4))
        p.set("chars", 1)
        p.set("cp", sptr("$a"))
        p.set("cn", ln("$a"))
    p.if_(("ne", "$a", 0), lambda: p.if_(("ne", tg("$a"), 1), with_chars))
    p.set("go", 1)

    def left():
        def chars_k():
            p.pcall("rt_u8clen", ["$p", "$i", "$e"])
            p.take("cl")
            p.pcall("rt_find_pos", ["$cp", "$cn", ("add", "$p", "$i"), "$cl", 0])
            p.take("k")
            p.if_(("eq", "$k", NEG1), lambda: p.set("k", 0), lambda: p.set("k", "$cl"))

        def ws_k():
            p.pcall("rm_ws_len", ["$p", "$i", "$e"])
            p.take("k")
        p.if_("$chars", chars_k, ws_k)
        p.if_("$k", lambda: p.set("i", ("add", "$i", "$k")), lambda: p.set("go", 0))
    p.while_(("and_", "$go", ("ltu", "$i", "$e")), left)
    p.set("go", 1)

    def right():
        def chars_k():
            p.set("j", ("sub", "$e", 1))
            p.while_(("and_", ("gtu", "$j", "$i"), ("eq", ("and", b8("$p", "$j"), 0xC0), 0x80)), lambda: p.set("j", ("sub", "$j", 1)))
            p.set("cl", ("sub", "$e", "$j"))
            p.pcall("rt_find_pos", ["$cp", "$cn", ("add", "$p", "$j"), "$cl", 0])
            p.take("k")
            p.if_(("eq", "$k", NEG1), lambda: p.set("k", 0), lambda: p.set("k", "$cl"))

        def ws_k():
            p.pcall("rm_ws_back", ["$p", "$e", "$i"])
            p.take("k")
        p.if_("$chars", chars_k, ws_k)
        p.if_("$k", lambda: p.set("e", ("sub", "$e", "$k")), lambda: p.set("go", 0))
    p.while_(("and_", "$go", ("gtu", "$e", "$i")), right)
    p.if_(("and_", ("eq", "$i", 0), ("eq", "$e", "$n")), lambda: p.ret("$o"))
    p.pcall("v_str", [("add", "$p", "$i"), ("sub", "$e", "$i")])
    p.emit("pret")

    # m_isoformat(o, args): DT (text) の isoformat = text をそのまま str にする (DT の text は cell を読む時に isoformat の形に直してある)
    p = _proc(L, "m_isoformat", 2, 1, "o", "args")
    p.vars_("t")
    p.set("t", tg("$o"))
    p.if_(eq_("$t", 9), lambda: (p.pcall("v_str", [sptr("$o"), ln("$o")]), p.emit("pret")))
    p.if_(eq_("$t", 5), lambda: throw(p, 4))
    throw(p, 7)
