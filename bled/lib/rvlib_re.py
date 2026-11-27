"""rvlib_re.py (D) -- pattern の検査: 小さい正規表現のプログラム (emit\\relite.py が作る bytes) を、文字列に search する。
手続き:
  root  = rt_re_search(prog, s) -> 0 / 1       prog = STR (プログラムの bytes)・s = STR。当たる = 1。ASCII でない文字を \\d \\w \\s 系の atom に当てる時は exc 9
  内部  = rt_re_step rt_re_at
プログラムの形は emit\\relite.py の docstring。backtracking は明示の配列 (heap) で回す (再帰なし)。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.lib import rvc  # noqa: E402

SRC = r'''
def rt_re_step(a, p, e) -> 1:
    c = ld8(p)
    t = ld8(a + 2)
    if c < 128:
        ok = 0
        if t == 0:
            ok = ld8(a + 3) == c
        elif t == 1:
            ok = c != 10
        else:
            ok = (ld8(a + 6 + (c >> 3)) >> (c & 7)) & 1
        if ok:
            return p + 1
        return NO_VAL
    if t == 0:
        return NO_VAL
    if ld8(a + 4):
        rt_raise(9, NONE)
        return NO_VAL
    if t == 2 and ld8(a + 3) == 0:
        return NO_VAL
    q = p + 1
    while q < e and (ld8(q) & 0xC0) == 0x80:
        q += 1
    return q

def rt_re_at(prog, e, st, ar) -> 1:
    na = ld8(prog + 1)
    endan = ld8(prog) & 2
    ai = 0
    p = st
    mode = 0
    res = 0
    done = 0
    while done == 0:
        if mode == 0:
            if ai == na:
                if endan == 0 or p == e:
                    res = 1
                    done = 1
                mode = 1
            else:
                a = prog + 8 + ai * 24
                mx = ld8(a + 1)
                cnt = 0
                q = p
                while (mx == 255 or cnt < mx) and q < e:
                    r = rt_re_step(a, q, e)
                    if r == NO_VAL:
                        break
                    q = r
                    cnt += 1
                if V(EXC):
                    done = 1
                if cnt < ld8(a):
                    mode = 1
                else:
                    st32(ar + ai * 8, cnt)
                    st32(ar + ai * 8 + 4, q)
                    p = q
                    ai += 1
        else:
            found = 0
            while ai > 0 and found == 0:
                ai -= 1
                a = prog + 8 + ai * 24
                cnt = ld32(ar + ai * 8)
                if cnt > ld8(a):
                    q = ld32(ar + ai * 8 + 4) - 1
                    while (ld8(q) & 0xC0) == 0x80:
                        q -= 1
                    st32(ar + ai * 8, cnt - 1)
                    st32(ar + ai * 8 + 4, q)
                    p = q
                    ai += 1
                    found = 1
            if found == 0:
                done = 1
            mode = 0
    return res

def rt_re_search(prog, s) -> 1:
    if ld32(s) != T_STR or ld32(prog) != T_STR:
        rt_raise(4, NONE)
        return 0
    pp = ld32(prog, 8)
    sp = ld32(s, 8)
    e = sp + ld32(s, 4)
    ar = rt_alloc(ld8(pp + 1) * 8 + 8)
    st = sp
    res = 0
    done = 0
    while done == 0:
        if rt_re_at(pp, e, st, ar):
            res = 1
            done = 1
        elif V(EXC) or (ld8(pp) & 1) or st >= e:
            done = 1
        else:
            st += 1
            while st < e and (ld8(st) & 0xC0) == 0x80:
                st += 1
    return res
'''

EXT_SIGS = dict(rt_raise=(2, 0), rt_alloc=(1, 1))


def sources():
    return [SRC]


def names():
    return [fd.name for s in sources() for fd in rvc._defs(s)]


def add(L):
    rvc.register_sigs(EXT_SIGS)
    for s in sources():
        rvc.register_sigs(s)
    for s in sources():
        rvc.compile_defs(L, s)
