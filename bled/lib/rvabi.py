"""rvabi.py -- rv lib の取り決めの定数と、手続きを書く小さな助け。ABI.md と合わせて読む。
DSL の式 (Mouth.ex): int = 定数・"$名" = 局所・"LIBL+64" のような str = 名前+数 (asm の記号)・(op, a, b) = 式。op = add sub mul divu remu and or xor shl shru eq ltu ne geu gtu leu not ld8 ld32 meq。
"""
from __future__ import annotations

# VS (番地 = LIBL + off)
HP, HEND, EXC, EXCV, CTX, STATUS, DCTX, HBASE, HDR = 0, 4, 8, 12, 16, 20, 24, 28, 32
W0, W1, W2, W3, W4, W5, W6 = 36, 40, 44, 48, 52, 56, 60
NONE_OFF, FALSE_OFF, TRUE_OFF = 64, 80, 96
NONE, FALSE, TRUE = "LIBL+64", "LIBL+80", "LIBL+96"          # handle (DSL の式として使える)

# tag
T_NONE, T_BOOL, T_INT, T_FLOAT, T_STR, T_LIST, T_DICT, T_DEC, T_DT, T_SET = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10

NO_VAL = 0xFFFFFFFF
TOO_BIG = 0xFFFFFFFE


def vget(off):
    """VS の語の値 (DSL の式)"""
    return ("ld32", "LIBL", off)


def vset(p, off, val):
    """VS の語に書く (val = DSL の式)"""
    p.ex("LIBL")
    p.ex(val)
    p.emit("st32 %d" % off)


def ld(base, off=0):
    """base (DSL の式) の番地の u32 + off"""
    return ("ld32", base, off)


def st(p, base, off, val):
    """base (DSL の式) の番地 + off に u32 を書く"""
    p.ex(base)
    p.ex(val)
    p.emit("st32 %d" % off)


def st8(p, base, off, val):
    p.ex(base)
    p.ex(val)
    p.emit("st8 %d" % off)


def tag(h):
    return ("ld32", h, 0)
