"""rvlib_core.py -- A1 コア: Python の値の部品 (lib_rt.wat の移し)。手続きは rvc.py の小さな言語で書く。
再帰が無い (BLEX 3 は再帰を許さない) ので、入れ子の container の比較・文字列化は、明示の stack (heap の先・または alloc した枠) で回す。
手続きの数の上限 (lib 全体 160) が効くので、小さい補助は rvc の macro (ISINT / ISNUM / ISCONT / OOM) に inline している。

手続き (tier 1・この file):
  rt_lget rt_dkey rt_dval rv_init rt_raise rt_thr rt_alloc v_none v_true v_false v_bool v_int rt_mk_txt v_str v_lit rt_mk_seq v_list v_push v_dict v_dset
  rt_dfind rt_eqs v_eq v_ne v_isinstance v_is_none v_truthy v_list_len v_list_get v_getattr v_getattr_d rt_ival
  v_leni rt_u8count rt_u8off rt_u8clen rt_norm_idx v_getitem rt_lcopy v_iter rt_find_pos v_in
  rt_sb_begin rt_sb_c rt_sb_put rt_sb_end rt_sb_int rt_sb_scalar rt_repr_cont v_str_of v_concat v_first v_col0
手続き (tier 2・rvlib_core_t2.py):
  rt_deccmp rt_cmpv v_lt v_gt v_le v_ge v_float v_add v_neg v_setitem v_slice rt_sorted rt_bi2 v_builtin

VS の作業の語: W0 (36)・W1 (40)・W2 (44) = v_getattr / v_getattr_d が「名前の key」の一時の STR object (12 byte) を置く。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.lib import rvc  # noqa: E402

SRC1 = r'''
def rt_lget(l, i) -> 1:
    return ld32(ld32(l, 12) + (i << 2))

def rt_dkey(d, i) -> 1:
    return ld32(ld32(d, 12) + (i << 2))

def rt_dval(d, i) -> 1:
    return ld32(ld32(d, 16) + (i << 2))

def rv_init(hb, he, ctx):
    setV(HP, hb)
    setV(HEND, he)
    setV(CTX, ctx)
    setV(HBASE, hb)
    setV(STATUS, 200)
    st32(LIBL + 64, T_NONE)
    st32(LIBL + 80, T_BOOL)
    st32(LIBL + 84, 0)
    st32(LIBL + 96, T_BOOL)
    st32(LIBL + 100, 1)

def rt_raise(t, v):
    if V(EXC) == 0:
        setV(EXC, t)
        setV(EXCV, v)

def rt_thr(t) -> 1:
    rt_raise(t, NONE)
    return NONE

def rt_alloc(n) -> 1:
    p = (V(HP) + 7) & 0xFFFFFFF8
    e = p + n
    if e < p or e > V(HEND):
        OOM()
    setV(HP, e)
    return p

def v_none() -> 1:
    return NONE

def v_true() -> 1:
    return TRUE

def v_false() -> 1:
    return FALSE

def v_bool(b) -> 1:
    if b:
        return TRUE
    return FALSE

def v_int(v) -> 1:
    p = rt_alloc(16)
    st32(p, T_INT)
    st32(p + 8, v)
    st32(p + 12, sx(v))
    return p

def rt_mk_txt(tag, p, n, copy) -> 1:
    if copy:
        o = rt_alloc(12 + n)
        st32(o + 8, o + 12)
        cpy(o + 12, p, n)
    else:
        o = rt_alloc(12)
        st32(o + 8, p)
    st32(o, tag)
    st32(o + 4, n)
    return o

def v_str(p, n) -> 1:
    return rt_mk_txt(T_STR, p, n, 1)

def v_lit(p, n) -> 1:
    return rt_mk_txt(T_STR, p, n, 0)

def rt_mk_seq(tag, cap) -> 1:
    if cap < 2:
        cap = 2
    o = rt_alloc(16)
    st32(o, tag)
    st32(o + 8, cap)
    st32(o + 12, rt_alloc(cap << 2))
    return o

def v_list() -> 1:
    return rt_mk_seq(T_LIST, 4)

def v_push(l, v):
    n = ld32(l, 4)
    cap = ld32(l, 8)
    if n >= cap:
        cap = (cap << 1) + 2
        nd = rt_alloc(cap << 2)
        cpy(nd, ld32(l, 12), n << 2)
        st32(l + 12, nd)
        st32(l + 8, cap)
    st32(ld32(l, 12) + (n << 2), v)
    st32(l + 4, n + 1)

def v_dict() -> 1:
    o = rt_alloc(20)
    st32(o, T_DICT)
    st32(o + 8, 4)
    st32(o + 12, rt_alloc(20))
    st32(o + 16, rt_alloc(20))
    return o

def rt_dfind(d, k) -> 1:
    n = ld32(d, 4)
    i = 0
    while i < n:
        if rt_eqs(dkey(d, i), k):
            return i
        i += 1
    return NO_VAL

def v_dset(d, k, v):
    i = rt_dfind(d, k)
    if i != NO_VAL:
        dvset(d, i, v)
        return
    n = ld32(d, 4)
    cap = ld32(d, 8)
    if n >= cap:
        cap = (cap << 1) + 2
        nk = rt_alloc(cap << 2)
        nv = rt_alloc(cap << 2)
        cpy(nk, ld32(d, 12), n << 2)
        cpy(nv, ld32(d, 16), n << 2)
        st32(d + 12, nk)
        st32(d + 16, nv)
        st32(d + 8, cap)
    st32(ld32(d, 12) + (n << 2), k)
    st32(ld32(d, 16) + (n << 2), v)
    st32(d + 4, n + 1)

def rt_ival(h) -> 1:
    if ld32(h) == T_BOOL:
        return ld32(h, 4)
    return ld32(h, 8)

def rt_eqs(a, b) -> 1:
    ta = ld32(a)
    tb = ld32(b)
    if ta == T_FLOAT or tb == T_FLOAT:
        if ta == T_DEC or tb == T_DEC:
            rt_raise(9, NONE)
            return 0
        if (ISNUM(a) or ta == T_FLOAT) and (ISNUM(b) or tb == T_FLOAT):
            return rt_deccmp(a, b) == 0
    if ISNUM(a) and ISNUM(b):
        if ISINT(a) and ISINT(b):
            return rt_ival(a) == rt_ival(b)
        return rt_deccmp(a, b) == 0
    if ta != tb:
        return 0
    if ta == T_NONE:
        return 1
    if ta == T_STR or ta == T_DT:
        return ld32(a, 4) == ld32(b, 4) and meq(ld32(a, 8), ld32(b, 8), ld32(a, 4))
    return 0

def v_eq(a, b) -> 1:
    if ISCONT(a) == 0 or ISCONT(b) == 0:
        return rt_eqs(a, b)
    if ld32(a) != ld32(b) or ld32(a, 4) != ld32(b, 4):
        return 0
    base = (V(HP) + 7) & 0xFFFFFFF8
    sp = base
    res = 1
    st32(sp, a)
    st32(sp + 4, b)
    sp += 8
    setV(HP, sp)
    while sp != base and res:
        sp -= 8
        setV(HP, sp)
        a = ld32(sp)
        b = ld32(sp, 4)
        t = ld32(a)
        n = ld32(a, 4)
        i = 0
        while i < n and res:
            x = 0
            if t == T_LIST:
                x = lget(a, i)
                y = lget(b, i)
            elif t == T_DICT:
                j = rt_dfind(b, dkey(a, i))
                if j == NO_VAL:
                    res = 0
                else:
                    x = dval(a, i)
                    y = dval(b, j)
            else:
                rt_raise(9, NONE)
                res = 0
            if x:
                if ISCONT(x) and ISCONT(y):
                    if ld32(x) != ld32(y) or ld32(x, 4) != ld32(y, 4):
                        res = 0
                    elif sp + 16 > V(HEND):
                        rt_raise(9, NONE)
                        res = 0
                    else:
                        st32(sp, x)
                        st32(sp + 4, y)
                        sp += 8
                        setV(HP, sp)
                elif rt_eqs(x, y) == 0:
                    res = 0
            i += 1
    setV(HP, base)
    return res

def v_ne(a, b) -> 1:
    return v_eq(a, b) == 0

def v_isinstance(v, tid) -> 1:
    t = ld32(v)
    if tid == T_INT:
        return t == T_INT or t == T_BOOL
    return t == tid

def v_is_none(v) -> 1:
    return ld32(v) == T_NONE

def v_truthy(v) -> 1:
    t = ld32(v)
    if t == T_NONE:
        return 0
    if t == T_BOOL:
        return ld32(v, 4)
    if t == T_INT:
        return ld32(v, 8) != 0
    if t == T_FLOAT:
        n = ld32(v, 20)
        if n == 0:
            rt_raise(9, NONE)
            return 0
        return not ((n == 3 and meq(ld32(v, 16), S("0.0"), 3)) or (n == 4 and meq(ld32(v, 16), S("-0.0"), 4)))
    if t == T_DEC:
        p = sptr(v)
        n = slen(v)
        i = 0
        while i < n:
            c = ld8(p + i)
            if c == 69 or c == 101:
                return 0
            if (c >= 49 and c <= 57) or c == 78 or c == 73:
                return 1
            i += 1
        return 0
    return ld32(v, 4) != 0

def v_leni(o) -> 1:
    t = ld32(o)
    if t == T_STR:
        return rt_u8count(sptr(o), slen(o))
    if ISCONT(o):
        return ld32(o, 4)
    rt_raise(4, NONE)
    return 0

def v_list_len(l) -> 1:
    return ld32(l, 4)

def v_list_get(l, i) -> 1:
    if i >= ld32(l, 4):
        return rt_thr(3)
    return lget(l, i)

def v_getattr_d(o, p, n, d) -> 1:
    if ld32(o) == T_DICT:
        st32(LIBL + 36, T_STR)
        st32(LIBL + 40, n)
        st32(LIBL + 44, p)
        i = rt_dfind(o, LIBL + 36)
        if i != NO_VAL:
            return dval(o, i)
    return d

def v_getattr(o, p, n) -> 1:
    r = v_getattr_d(o, p, n, 0)
    if r == 0:
        return rt_thr(7)
    return r

def rt_u8count(p, n) -> 1:
    i = 0
    k = 0
    while i < n:
        if (ld8(p + i) & 0xC0) != 0x80:
            k += 1
        i += 1
    return k

def rt_u8off(p, n, k) -> 1:
    i = 0
    while i < n:
        if (ld8(p + i) & 0xC0) != 0x80:
            if k == 0:
                return i
            k -= 1
        i += 1
    return n

def rt_u8clen(p, i, n) -> 1:
    c = 0
    if i < n:
        c = ld8(p + i)
    l = 1
    if c >= 0xF0:
        l = 4
    elif c >= 0xE0:
        l = 3
    elif c >= 0xC0:
        l = 2
    if i + l > n:
        l = n - i
    return l

def rt_norm_idx(k, n) -> 1:
    i = rt_ival(k)
    if lts(i, 0):
        i += n
    if lts(i, 0) or ges(i, n):
        return NO_VAL
    return i

def v_getitem(o, k) -> 1:
    t = ld32(o)
    if t == T_DICT:
        if ISINT(k):
            i = rt_norm_idx(k, ld32(o, 4))
            if i == NO_VAL:
                return rt_thr(3)
            return dval(o, i)
        i = rt_dfind(o, k)
        if i == NO_VAL:
            rt_raise(2, k)
            return NONE
        return dval(o, i)
    if t == T_LIST:
        if ISINT(k) == 0:
            return rt_thr(4)
        i = rt_norm_idx(k, ld32(o, 4))
        if i == NO_VAL:
            return rt_thr(3)
        return lget(o, i)
    if t == T_STR:
        if ISINT(k) == 0:
            return rt_thr(4)
        p = sptr(o)
        n = slen(o)
        i = rt_norm_idx(k, rt_u8count(p, n))
        if i == NO_VAL:
            return rt_thr(3)
        off = rt_u8off(p, n, i)
        return v_str(p + off, rt_u8clen(p, off, n))
    return rt_thr(4)

def rt_lcopy(l, tag) -> 1:
    n = ld32(l, 4)
    o = rt_mk_seq(tag, n)
    cpy(ld32(o, 12), ld32(l, 12), n << 2)
    st32(o + 4, n)
    return o

def v_iter(o) -> 1:
    t = ld32(o)
    if t == T_LIST:
        return o
    if t == T_SET:
        return rt_lcopy(o, T_LIST)
    if t == T_DICT:
        n = ld32(o, 4)
        r = rt_mk_seq(T_LIST, n)
        i = 0
        while i < n:
            v_push(r, dkey(o, i))
            i += 1
        return r
    if t == T_STR:
        p = sptr(o)
        n = slen(o)
        r = v_list()
        i = 0
        while i < n:
            cl = rt_u8clen(p, i, n)
            v_push(r, v_str(p + i, cl))
            i += cl
        return r
    return rt_thr(4)

def rt_find_pos(h, hn, nd, nn, frm) -> 1:
    i = frm
    while i + nn <= hn:
        if meq(h + i, nd, nn):
            return i
        i += 1
    return NO_VAL

def v_in(a, c) -> 1:
    t = ld32(c)
    if t == T_STR:
        if ld32(a) != T_STR:
            rt_raise(4, NONE)
            return 0
        return rt_find_pos(sptr(c), slen(c), sptr(a), slen(a), 0) != NO_VAL
    if t == T_LIST or t == T_SET:
        n = ld32(c, 4)
        i = 0
        while i < n:
            if v_eq(lget(c, i), a):
                return 1
            i += 1
        return 0
    if t == T_DICT:
        return rt_dfind(c, a) != NO_VAL
    rt_raise(4, NONE)
    return 0

def v_list_in(a, c) -> 1:
    if c == 0 or ld32(c) != T_LIST:
        return 0
    return v_in(a, c)

def rt_sb_begin() -> 1:
    return rt_alloc(12)

def rt_sb_c(c):
    hp = V(HP)
    if hp >= V(HEND):
        OOM()
    st8(hp, c)
    setV(HP, hp + 1)

def rt_sb_put(p, n):
    hp = V(HP)
    if hp + n < hp or hp + n > V(HEND):
        OOM()
    cpy(hp, p, n)
    setV(HP, hp + n)

def rt_sb_end(s, tag) -> 1:
    st32(s, tag)
    st32(s + 4, V(HP) - (s + 12))
    st32(s + 8, s + 12)
    return s

def rt_sb_int(v):
    u = v
    if lts(v, 0):
        rt_sb_c(45)
        u = 0 - v
    n = 1
    t = u
    while t >= 10:
        t = t // 10
        n += 1
    hp = V(HP)
    if hp + n > V(HEND):
        OOM()
    setV(HP, hp + n)
    i = n
    while i > 0:
        i -= 1
        st8(hp + i, 48 + u % 10)
        u = u // 10

def rt_sb_scalar(v, q):
    t = ld32(v)
    if t == T_NONE:
        PUT("None")
    elif t == T_BOOL:
        if ld32(v, 4):
            PUT("True")
        else:
            PUT("False")
    elif t == T_INT:
        rt_sb_int(ld32(v, 8))
    elif (t == T_STR and q) or (t == T_DEC and q):
        p = sptr(v)
        n = slen(v)
        if t == T_DEC:
            PUT("Decimal(")
        qc = 39
        a1 = 0
        a2 = 0
        i = 0
        while i < n:
            c = ld8(p + i)
            if c == 39:
                a1 = 1
            if c == 34:
                a2 = 1
            i += 1
        if a1 and a2 == 0:
            qc = 34
        rt_sb_c(qc)
        i = 0
        while i < n:
            c = ld8(p + i)
            if c == qc or c == 92:
                rt_sb_c(92)
                rt_sb_c(c)
            elif c == 10:
                PUT("\\n")
            elif c == 13:
                PUT("\\r")
            elif c == 9:
                PUT("\\t")
            elif c < 32 or c == 127:
                PUT("\\x")
                a1 = c >> 4
                a2 = c & 15
                rt_sb_c(48 + a1 if a1 < 10 else 87 + a1)
                rt_sb_c(48 + a2 if a2 < 10 else 87 + a2)
            else:
                rt_sb_c(c)
            i += 1
        rt_sb_c(qc)
        if t == T_DEC:
            rt_sb_c(41)
    elif t == T_STR or t == T_DEC or t == T_DT:
        rt_sb_put(sptr(v), slen(v))
    elif t == T_FLOAT and ld32(v, 20) != 0:
        rt_sb_put(ld32(v, 16), ld32(v, 20))
    else:
        rt_raise(9, NONE)

def rt_repr_cont(v, stk):
    d = 0
    cur = v
    while 1:
        t = ld32(cur)
        if ISCONT(cur):
            n = ld32(cur, 4)
            if t == T_SET and n == 0:
                PUT("set()")
            else:
                rt_sb_c(91 if t == T_LIST else 123)
                if n == 0:
                    rt_sb_c(93 if t == T_LIST else 125)
                else:
                    if d >= 32 or stk == 0:
                        rt_raise(9, NONE)
                        return
                    st32(stk + (d << 3), cur)
                    st32(stk + (d << 3) + 4, 0)
                    d += 1
        else:
            rt_sb_scalar(cur, d)
        cur = 0
        while d > 0 and cur == 0:
            f = stk + ((d - 1) << 3)
            c = ld32(f)
            i = ld32(f, 4)
            t = ld32(c)
            if i >= ld32(c, 4):
                rt_sb_c(93 if t == T_LIST else 125)
                d -= 1
            else:
                if i > 0:
                    PUT(", ")
                st32(f + 4, i + 1)
                if t == T_DICT:
                    rt_sb_scalar(dkey(c, i), 1)
                    PUT(": ")
                    cur = dval(c, i)
                else:
                    cur = lget(c, i)
        if cur == 0:
            break

def v_str_of(v) -> 1:
    if ld32(v) == T_STR:
        return v
    if ld32(v) == T_DICT and ld32(v, 4) == 4:
        st = v_getattr_d(v, S("status"), 6, 0)
        ms = v_getattr_d(v, S("message"), 7, 0)
        if st and ms and v_getattr_d(v, S("code"), 4, 0) and v_getattr_d(v, S("details"), 7, 0):
            if ld32(st) == T_INT and ld32(ms) == T_STR:
                s = rt_sb_begin()
                rt_sb_int(ld32(st, 8))
                PUT(": ")
                rt_sb_put(sptr(ms), slen(ms))
                return rt_sb_end(s, T_STR)
    stk = 0
    if ISCONT(v):
        stk = rt_alloc(264)
    s = rt_sb_begin()
    rt_repr_cont(v, stk)
    return rt_sb_end(s, T_STR)

def v_concat(l) -> 1:
    n = ld32(l, 4)
    stk = 0
    i = 0
    while i < n:
        x = lget(l, i)
        if ISCONT(x):
            stk = rt_alloc(264)
            break
        i += 1
    s = rt_sb_begin()
    i = 0
    while i < n:
        rt_repr_cont(lget(l, i), stk)
        i += 1
    return rt_sb_end(s, T_STR)

def v_first(l) -> 1:
    if v_list_len(l) == 0:
        return NONE
    return v_list_get(l, 0)

def v_col0(l) -> 1:
    r = v_list()
    n = v_list_len(l)
    i = 0
    while i < n:
        v_push(r, dval(v_list_get(l, i), 0))
        i += 1
    return r
'''

from bled.lib.rvlib_core_t2 import SRC2  # noqa: E402


def sources():
    return [SRC1, SRC2]


def names():
    out = []
    for s in sources():
        out += [fd.name for fd in rvc._defs(s)]
    return out


def add(L):
    for s in sources():
        rvc.register_sigs(s)
    for s in sources():
        rvc.compile_defs(L, s)
