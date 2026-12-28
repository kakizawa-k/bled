"""rvlib_app.py -- : app 層 (要求・DB の呼び出し・JSON・応答・検査の部品)。lib_op.wat・lib_op2.wat・lib_core.wat・mouth_common.wat の BLEX 3 への移し。
手続きは rvc.py (A1 の小さな言語) で書く。DB・要求・応答の命令 (RESC・REQ・CALLD・TXC・RESP) だけは rvc に無いので、`ap_sys` 1 つに DSL で束ねた。
仕様の読み方・形の取り決め = ABI_NOTES.md の「A3」の節。

手続き (root = SIGS.txt / 口が直に呼ぶ物):
  app_err app_err0 verr_add verr_flush param_conv param_one body_pre body_is_dict bchk req_path set_path req_query req_body req_has_body
  ctx_get rv_ctx_build rv_ridstr rv_ipstr x_run x_rows x_exec cell_true out_ok out_exc v_rows v_from_json v_to_json
内部 (`ap_` で始まる): ap_sys ap_vt ap_body ap_cell ap_dec ap_jb ap_jmem ap_jstr ap_jwint ap_jc ap_jws ap_jexp ap_jscan ap_jstrval ap_jnum ap_jlit ap_jval ap_rcell
"""
from __future__ import annotations

import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from bled.lib import rvc  # noqa: E402
from bled.lib import bledlib  # noqa: E402

# ───── VS の A3 の語 (ABI_NOTES.md) ─────
PATHT, BPTR, BLEN, BST, TXD, JP, JE, RP, RE_, VERR = 112, 176, 180, 184, 188, 192, 196, 200, 204, 208
CONSTS = dict(A_PATHT=PATHT, A_BPTR=BPTR, A_BLEN=BLEN, A_BST=BST, A_TXD=TXD, A_JP=JP, A_JE=JE, A_RP=RP, A_RE=RE_, A_VERR=VERR)
for _n, _o in bledlib.OFFS.items():
    CONSTS["CX_" + _n] = _o               # ctx の欄の番地 (ctx + CX_xxx で使う。立即 offset ではない: lib の operand offset は 60 以下)

# 検査の誤りの型の表 (1 つ 32 byte: 名前 + 0 の詰め + 最後の byte = 名前の長さ)
VT = ["missing", "int_parsing", "float_parsing", "bool_parsing", "literal_error", "greater_than_equal", "less_than_equal", "string_too_short",
      "string_too_long", "string_type", "int_type", "float_type", "bool_type", "list_type", "dict_type", "json_invalid", "model_attributes_type"]
VT_TEXT = "".join(n + "\x00" * (31 - len(n)) + chr(len(n)) for n in VT)
ESC = ["\x00"] * 32
for _c, _e in ((8, "b"), (9, "t"), (10, "n"), (12, "f"), (13, "r")):
    ESC[_c] = _e
ESC_TEXT = "".join(ESC)
# bool の文字列の表 (1 つ 8 byte: [長さ][16 = true / 0 = false][文字 6 byte まで])
BT_TEXT = "".join(chr(len(w)) + chr(16 * v) + w + "\x00" * (6 - len(w)) for w, v in
                  (("1", 1), ("true", 1), ("on", 1), ("yes", 1), ("t", 1), ("y", 1), ("0", 0), ("false", 0), ("off", 0), ("no", 0), ("f", 0), ("n", 0)))
# ctx の dict の表 (1 つ = [種類][列][key の長さ][key]・種類 0 = text の列 (STR)・1 = 10 進の列 (INT)・2 = JSON の列)。
# 共通の表 (bled/contract/common.json) の式 c.ctx の列 (cols・col_types) から出す (ctx の形は、そこ 1 か所。ここに欄の名前を並べない)。
CT_KIND = {"text": 0, "int": 1, "json": 2}


def ctx_table(common=None):
    from bled.chain.chain import Ctx
    e = next(x for x in (common or Ctx().common)["exprs"] if x["key"] == "ctx")
    bad = [(c, t) for c, t in zip(e["cols"], e["col_types"]) if t not in CT_KIND]
    if bad or len(e["cols"]) != len(e["col_types"]) or not e["cols"]:
        raise ValueError("common expression ctx: the shared part reads only the column types %s; got %r" % (sorted(CT_KIND), list(zip(e["cols"], e["col_types"]))))
    return [(CT_KIND[t], i, c) for i, (c, t) in enumerate(zip(e["cols"], e["col_types"]))]


CT_ENT = ctx_table()
CT_TEXT = "".join(chr(k) + chr(c) + chr(len(n)) + n for k, c, n in CT_ENT)

# ほかの部品・bledlib の手続きの署名 (rvc が呼ぶ時に要る)
EXT_SIGS = dict(
    rt_raise=(2, 0), rt_alloc=(1, 1), rt_mk_txt=(4, 1), v_list=(0, 1), v_push=(2, 0), v_dict=(0, 1), v_dset=(3, 0), v_lit=(2, 1), v_str=(2, 1), v_int=(1, 1),
    v_str_of=(1, 1), v_list_len=(1, 1), v_list_get=(2, 1), v_getattr=(3, 1), v_getattr_d=(4, 1), v_truthy=(1, 1), v_in=(2, 1), v_leni=(1, 1),
    v_lt=(2, 1), v_gt=(2, 1), v_builtin=(2, 1), m_lower=(2, 1), f500=(1, 0), fail=(7, 0), decode=(3, 1))

SRC = r'''
def ap_vt(lp, ll, i):
    t = S(@VT@) + i * 32
    verr_add(lp, ll, t, ld8(t + 31))

def verr_add(lp, ll, tp, tl):
    if V(A_VERR) == 0:
        setV(A_VERR, v_list())
    d = v_dict()
    v_dset(d, v_lit(S("loc"), 3), v_lit(lp, ll))
    v_dset(d, v_lit(S("type"), 4), v_lit(tp, tl))
    v_push(V(A_VERR), d)

def verr_flush():
    e = V(A_VERR)
    if e == 0:
        return
    if v_list_len(e) == 0:
        return
    d = v_dict()
    v_dset(d, v_lit(S("fields"), 6), e)
    app_err(422, S("E_VALIDATION"), 12, v_lit(S("request validation failed"), 25), d)

def app_err(st, cp, cl, msg, det) -> 1:
    d = v_dict()
    v_dset(d, v_lit(S("status"), 6), v_int(st))
    v_dset(d, v_lit(S("code"), 4), v_lit(cp, cl))
    v_dset(d, v_lit(S("message"), 7), msg)
    v_dset(d, v_lit(S("details"), 7), det)
    rt_raise(1, d)
    return NONE

def app_err0(st, cp, cl, msg, det) -> 1:
    app_err(st, cp, cl, msg, det)
    if V(EXC) == 1:
        d = V(EXCV)
        if tag(d) == T_DICT:
            v_dset(d, v_lit(S("origin"), 6), FALSE)
    return NONE

def set_path(i, p, n):
    if i < 8:
        st32(LIBL + 112 + i * 8, p)
        st32(LIBL + 116 + i * 8, n)

def req_path(i) -> 1:
    if i >= 8:
        rt_raise(9, NONE)
        return NONE
    return v_str(ld32(LIBL + 112 + i * 8), ld32(LIBL + 116 + i * 8))

def req_header(np, nn) -> 1:
    if nn != 15:
        return NONE
    if meq(S("idempotency-key"), np, 15) == 0:
        return NONE
    d = rt_alloc(0)
    l = ap_sys(5, d, V(HEND) - d, 0)
    if l >= TOO_BIG:
        return NONE
    setV(HP, d + l)
    return v_str(d, l)

def ap_body() -> 2:
    if V(A_BPTR) == 0:
        d = rt_alloc(0)
        cap = V(HEND) - d
        if cap > 0xB000:
            cap = 0xB000
        l = ap_sys(1, d, cap, 0)
        if l == TOO_BIG:
            ap_sys(4, 413, S("bad request"), 11)
        if l >= TOO_BIG:
            l = 0
        setV(A_BPTR, d)
        setV(A_BLEN, l)
        setV(HP, d + l)
    return V(A_BPTR), V(A_BLEN)

def body_pre(required) -> 1:
    p, n = ap_body()
    if n == 0:
        if required:
            ap_vt(S("body"), 4, 0)
        return NONE
    b = v_from_json(p, n)
    e = V(EXC)
    if e != 0:
        if e != 5:
            return NONE
        setV(EXC, 0)
        ap_vt(S("body.0"), 6, 15)
        return NONE
    if tag(b) == T_NONE:
        if required:
            ap_vt(S("body"), 4, 0)
    return b

def body_is_dict(b) -> 1:
    t = tag(b)
    if t == T_NONE:
        return 0
    if t != T_DICT:
        ap_vt(S("body"), 4, 16)
        return 0
    return 1

def bchk(d, locp, locl, np, nl, kind, nullable, required):
    v = v_getattr_d(d, np, nl, 0)
    if v == 0:
        if required:
            ap_vt(locp, locl, 0)
        return
    t = tag(v)
    k = kind
    if k > 6:
        k = 6
    if t == T_NONE:
        if nullable or kind == 0:
            return
        ap_vt(locp, locl, 8 + k)
        return
    if kind == 0 or kind > 6:
        return
    # 欄の型ごとの、受ける値の型の印 (bit = 値の型 - 1): str = 文字列・int = 整数だけ・float = 整数か小数・bool = 真偽・list・object。真偽を、数として受けない
    if (ld8(S("\x10\x04\x0c\x02\x20\x40") + kind - 1) >> (t - 1)) & 1 == 0:
        ap_vt(locp, locl, 8 + k)

def param_one(blk, raw) -> 1:
    lp = ld32(blk, 4)
    ll = ld32(blk, 8)
    kind = ld32(blk, 12)
    if kind == 0:
        a = ld32(blk, 44)
        if tag(a) != T_NONE and v_in(raw, a) == 0:
            ap_vt(lp, ll, 4)
            return NONE
        a = ld32(blk, 36)
        if tag(a) != T_NONE and ld32(a, 8) > v_leni(raw):
            ap_vt(lp, ll, 7)
            return NONE
        a = ld32(blk, 40)
        if tag(a) != T_NONE and v_leni(raw) > ld32(a, 8):
            ap_vt(lp, ll, 8)
            return NONE
        return raw
    if kind <= 2:
        a = v_list()
        v_push(a, raw)
        v = v_builtin(kind + 1, a)
        e = V(EXC)
        if e != 0:
            if e == 9 or e == 10:
                return NONE
            setV(EXC, 0)
            ap_vt(lp, ll, kind)
            return NONE
        a = ld32(blk, 28)
        if tag(a) != T_NONE and v_lt(v, a):
            ap_vt(lp, ll, 5)
            return NONE
        a = ld32(blk, 32)
        if tag(a) != T_NONE and v_gt(v, a):
            ap_vt(lp, ll, 6)
            return NONE
        return v
    s = m_lower(raw, v_list())
    if V(EXC) != 0:
        return NONE
    p = sptr(s)
    n = slen(s)
    i = 0
    while i < 12:
        a = S(@BT@) + i * 8
        if ld8(a) == n and meq(a + 2, p, n):
            return ld8(a, 1) + LIBL + 80
        i = i + 1
    ap_vt(lp, ll, 3)
    return NONE

def param_conv(blk) -> 1:
    raw = ld32(blk, 0)
    lp = ld32(blk, 4)
    ll = ld32(blk, 8)
    req = ld32(blk, 16)
    dflt = ld32(blk, 24)
    if ld32(blk, 20) != 0:
        n = v_list_len(raw)
        if n == 0:
            if req:
                ap_vt(lp, ll, 0)
                return NONE
            return dflt
        out = v_list()
        i = 0
        while i < n:
            v_push(out, param_one(blk, v_list_get(raw, i)))
            i = i + 1
        return out
    if tag(raw) == T_NONE:
        if req:
            ap_vt(lp, ll, 0)
            return NONE
        return dflt
    return param_one(blk, raw)

def req_query(np, nn, all) -> 1:
    ctx = V(CTX)
    res = v_list()
    pql = ld32(ctx + CX_pql)
    qpos = ld32(ctx + CX_qpos)
    ql = 0
    if qpos < pql:
        ql = pql - qpos - 1
    qp = ctx + CX_PQ + qpos + 1
    found = 0
    i = 0
    while i < ql:
        s = i
        e = s
        while e < ql and ld8(qp + e) != 38:
            e = e + 1
        q = s
        while q < e and ld8(qp + q) != 61:
            q = q + 1
        scr = rt_alloc(q - s + 4)
        kl = decode(qp + s, q - s, scr)
        if kl == nn and meq(scr, np, nn):
            if q < e:
                n = e - q - 1
                o = rt_alloc(12 + n)
                st32(o, 0, T_STR)
                st32(o, 4, decode(qp + q + 1, n, o + 12))
                st32(o, 8, o + 12)
            else:
                o = v_str(0, 0)
            v_push(res, o)
            found = 1
            if all == 0:
                break
        i = e + 1
    if all != 0:
        return res
    if found != 0:
        return v_list_get(res, 0)
    return NONE

def ctx_get() -> 1:
    return V(DCTX)

def rv_ridstr() -> 1:
    ctx = V(CTX)
    return v_str(ctx + CX_RID, ld32(ctx + CX_ridl))

def rv_ipstr() -> 1:
    ctx = V(CTX)
    return v_str(ctx + CX_IP, ld32(ctx + CX_ipl))

def ap_cell(c) -> 3:
    d = rt_alloc(0)
    l = ap_sys(0, c + 1, d, V(HEND) - d)
    if l == NO_VAL:
        return 0, 0, 1
    if l == TOO_BIG:
        rt_raise(10, NONE)
        return 0, 0, 1
    setV(HP, d + l)
    return d, l, 0

def ap_dec(p, l) -> 1:
    v = 0
    i = 0
    while i < l:
        v = v * 10 + ld8(p + i) - 48
        i = i + 1
    return v

def cell_true(r, c) -> 1:
    p, l, nl = ap_cell(c)
    if l == 0:
        return 0
    return ld8(p) == 116

def rv_ctx_build():
    d = v_dict()
    t = S(@CT@)
    i = 0
    while i < @CTN@:
        k = ld8(t)
        n = ld8(t, 2)
        p, l, nl = ap_cell(ld8(t, 1))
        if k == 0:
            h = v_lit(p, l)
        elif k == 1:
            h = v_int(ap_dec(p, l))
        else:
            h = v_from_json(p, l)
        v_dset(d, v_lit(t + 3, n), h)
        t = t + 3 + n
        i = i + 1
    setV(DCTX, d)

def x_run(no, args) -> 1:
    if V(EXC) != 0:
        return 0
    n = v_list_len(args)
    if n > 16:
        rt_raise(9, NONE)
        return 0
    argv = V(CTX) + CX_ARGV
    i = 0
    while i < n:
        v = v_list_get(args, i)
        t = tag(v)
        if t == T_NONE:
            p = S("\x01N")
            l = 2
        elif t == T_BOOL:
            if ld32(v, 4) != 0:
                p = S("true")
                l = 4
            else:
                p = S("false")
                l = 5
        elif t == T_LIST or t == T_DICT or t == T_SET:
            p = rt_alloc(0)
            e = V(HEND) - 512
            l = 0
            if e > p:
                l = v_to_json(v, p, e - p)
            else:
                rt_raise(10, NONE)
            setV(HP, p + l)
        else:
            r = v_str_of(v)
            p = sptr(r)
            l = slen(r)
        st32(argv + i * 8, p)
        st32(argv + i * 8 + 4, l)
        i = i + 1
    if V(EXC) != 0:
        return 0
    if ap_sys(2, no, argv, n) != 0:
        rt_raise(8, NONE)
        return 0
    return 1

def x_rows(no, args, spec, ncols) -> 1:
    if x_run(no, args) == 0:
        return NONE
    return v_rows(spec, ncols)

def x_exec(no, args) -> 1:
    if x_run(no, args) == 0:
        return 0xFFFFFFFF
    p, l, nl = ap_cell(0)
    return ap_dec(p, l)

def out_exc():
    e = V(EXC)
    ctx = V(CTX)
    if e == 9:
        ap_sys(4, 599, S("true"), 4)
        return
    if e != 1:
        f500(ctx)
        return
    d = V(EXCV)
    st = ld32(v_getattr(d, S("status"), 6), 8)
    c = v_getattr(d, S("code"), 4)
    m = v_getattr(d, S("message"), 7)
    det = v_getattr(d, S("details"), 7)
    setV(EXC, 0)
    au = 0
    if tag(det) != T_NONE:
        n = v_to_json(det, ctx + CX_DET, 3072)
        if V(EXC) != 0:
            setV(EXC, 0)
            f500(ctx)
            return
        st32(ctx + CX_o_DET, n)
        au = 16
    else:
        st32(ctx + CX_o_DET, 0)
    if st == 403:
        au = au + 1
        if v_truthy(v_getattr_d(d, S("origin"), 6, TRUE)):
            au = au + 1
    mp = sptr(m)
    ml = slen(m)
    q = rt_alloc(0)
    n = V(HEND) - 512
    if tag(m) == T_STR and n > q:
        n = v_to_json(m, q, n - q)
        if V(EXC) != 0:
            setV(EXC, 0)
            f500(ctx)
            return
        mp = q + 1
        ml = n - 2
    fail(ctx, st, sptr(c), slen(c), mp, ml, au)

def out_ok(h):
    if V(EXC) != 0:
        out_exc()
        return
    if V(A_TXD) == 0:
        if ap_sys(3, 0, 0, 0) != 0:
            rt_raise(8, NONE)
            out_exc()
            return
    ctx = V(CTX)
    outp = ld32(ctx + CX_outp)
    st = V(STATUS)
    if st == 0:
        st = 200
    if st == 204:
        ap_sys(4, 204, outp, 0)
        return
    n = v_to_json(h, outp, ld32(ctx + CX_outc))
    if V(EXC) != 0:
        out_exc()
        return
    ap_sys(4, st, outp, n)

# ───── JSON の書き手 (heap の終わりの 512 byte を枠に使う・再帰なし) ─────
def ap_jb(c):
    p = V(A_JP)
    if p < V(A_JE):
        st8(p, 0, c)
        setV(A_JP, p + 1)
    else:
        rt_raise(10, NONE)

def ap_jmem(s, n):
    p = V(A_JP)
    if n > V(A_JE) - p:
        rt_raise(10, NONE)
        return
    cpy(p, s, n)
    setV(A_JP, p + n)

def ap_jstr(s, n):
    ap_jb(34)
    i = 0
    while i < n:
        c = ld8(s + i)
        if c == 34 or c == 92:
            ap_jb(92)
            ap_jb(c)
        elif c < 32:
            e = ld8(S(@ESC@) + c)
            if e != 0:
                ap_jb(92)
                ap_jb(e)
            else:
                ap_jmem(S("\\u00"), 4)
                ap_jb(ld8(S("0123456789abcdef") + (c >> 4)))
                ap_jb(ld8(S("0123456789abcdef") + (c & 15)))
        else:
            ap_jb(c)
        i = i + 1
    ap_jb(34)

def ap_jwint(v):
    if v > 0x7FFFFFFF:
        ap_jb(45)
        v = 0 - v
    dv = 1
    while v // dv >= 10:
        dv = dv * 10
    while dv != 0:
        ap_jb(48 + v // dv)
        v = v % dv
        dv = dv // 10

def v_to_json(v, dst, cap) -> 1:
    sb = V(HEND) - 512
    if sb < V(HP):
        rt_raise(10, NONE)
        return 0
    setV(A_JP, dst)
    setV(A_JE, dst + cap)
    sp = 0
    mode = 0
    while 1:
        if mode == 0:
            t = tag(v)
            mode = 2
            if t == T_NONE:
                ap_jmem(S("null"), 4)
            elif t == T_BOOL:
                if ld32(v, 4) != 0:
                    ap_jmem(S("true"), 4)
                else:
                    ap_jmem(S("false"), 5)
            elif t == T_INT:
                ap_jwint(ld32(v, 8))
            elif t == T_STR or t == T_DT:
                ap_jstr(sptr(v), slen(v))
            elif t == T_DEC:
                ap_jmem(sptr(v), slen(v))
            elif t == T_LIST or t == T_SET or t == T_DICT:
                if t == T_DICT:
                    ap_jb(123)
                else:
                    ap_jb(91)
                if sp >= 64:
                    rt_raise(10, NONE)
                    break
                st32(sb + sp * 8, v)
                st32(sb + sp * 8 + 4, 0)
                sp = sp + 1
                mode = 1
            else:
                if t == T_FLOAT and ld32(v, 20) != 0:
                    ap_jmem(ld32(v, 16), ld32(v, 20))
                    mode = 2
                    continue
                if t == T_FLOAT:
                    rt_raise(9, NONE)
                else:
                    rt_raise(4, NONE)
                break
        elif mode == 1:
            fr = sb + sp * 8 - 8
            c = ld32(fr)
            i = ld32(fr, 4)
            if i >= ld32(c, 4):
                if tag(c) == T_DICT:
                    ap_jb(125)
                else:
                    ap_jb(93)
                sp = sp - 1
                mode = 2
            else:
                if i != 0:
                    ap_jb(44)
                st32(fr, 4, i + 1)
                if tag(c) == T_DICT:
                    k = dkey(c, i)
                    if tag(k) != T_STR:
                        rt_raise(4, NONE)
                        break
                    ap_jstr(sptr(k), slen(k))
                    ap_jb(58)
                    v = dval(c, i)
                else:
                    v = lget(c, i)
                mode = 0
        else:
            if sp == 0:
                break
            mode = 1
    return V(A_JP) - dst

# ───── JSON の読み手 (heap の終わりの 1024 byte を枠に一時に取る・再帰なし。文字列は escape が無ければ元の text を指す) ─────
def ap_jc() -> 1:
    p = V(A_RP)
    if p < V(A_RE):
        return ld8(p)
    return 0xFFFFFFFF

def ap_jws():
    p = V(A_RP)
    e = V(A_RE)
    while p < e:
        c = ld8(p)
        if c == 32 or c == 9 or c == 10 or c == 13:
            p = p + 1
        else:
            break
    setV(A_RP, p)

def ap_jexp(ch):
    ap_jws()
    if ap_jc() == ch:
        setV(A_RP, V(A_RP) + 1)
    else:
        rt_raise(5, NONE)

def ap_jlit(k, n) -> 1:
    p = V(A_RP)
    if V(A_RE) - p >= n and meq(p, k, n):
        setV(A_RP, p + n)
        return 1
    rt_raise(5, NONE)
    return 0

def ap_jscan() -> 3:
    s = V(A_RP) + 1
    e = V(A_RE)
    i = s
    esc = 0
    while i < e:
        c = ld8(i)
        if c == 34:
            setV(A_RP, i + 1)
            return s, i - s, esc
        if c < 32:
            break
        if c == 92:
            esc = 1
            i = i + 2
        else:
            i = i + 1
    rt_raise(5, NONE)
    return 0, 0, 0

def ap_jstrval() -> 1:
    s, n, esc = ap_jscan()
    if V(EXC) != 0:
        return NONE
    if esc == 0:
        return rt_mk_txt(T_STR, s, n, 0)
    o = rt_alloc(12 + n)
    w = o + 12
    i = s
    e = s + n
    pend = 0
    while i < e:
        c = ld8(i)
        if c != 92:
            st8(w, 0, c)
            w = w + 1
            i = i + 1
        else:
            x = ld8(i + 1)
            i = i + 2
            r = 0xFFFFFFFF
            if x == 34 or x == 92 or x == 47:
                r = x
            elif x == 98:
                r = 8
            elif x == 102:
                r = 12
            elif x == 110:
                r = 10
            elif x == 114:
                r = 13
            elif x == 116:
                r = 9
            if r != 0xFFFFFFFF:
                st8(w, 0, r)
                w = w + 1
            elif x == 117 and i + 4 <= e:
                cp = 0
                j = 0
                while j < 4:
                    y = ld8(i + j)
                    if y - 48 < 10:
                        y = y - 48
                    elif (y | 32) - 97 < 6:
                        y = (y | 32) - 87
                    else:
                        y = 0xFFFFFFFF
                        break
                    cp = (cp << 4) | y
                    j = j + 1
                if y == 0xFFFFFFFF:
                    rt_raise(5, NONE)
                    return NONE
                i = i + 4
                if pend != 0:
                    if cp < 0xDC00 or cp >= 0xE000:
                        rt_raise(5, NONE)
                        return NONE
                    cp = 0x10000 + (((pend - 0xD800) << 10) | (cp - 0xDC00))
                    pend = 0
                elif cp >= 0xD800 and cp < 0xDC00 and i + 2 <= e and ld8(i) == 92 and ld8(i + 1) == 117:
                    pend = cp
                if pend == 0:
                    j = 1 + (cp >= 0x80) + (cp >= 0x800) + (cp >= 0x10000)
                    if j == 1:
                        st8(w, 0, cp)
                    else:
                        x = j - 1
                        while x > 0:
                            st8(w + x, 0x80 | (cp & 63))
                            cp = cp >> 6
                            x = x - 1
                        st8(w, 0, ((0xFF00 >> j) & 0xFF) | cp)
                    w = w + j
            else:
                rt_raise(5, NONE)
                return NONE
    if pend != 0:
        rt_raise(5, NONE)
        return NONE
    st32(o, 0, T_STR)
    st32(o, 4, w - o - 12)
    st32(o, 8, o + 12)
    return o

def ap_jnum(mk) -> 3:
    s = V(A_RP)
    e = V(A_RE)
    i = s
    if ld8(i) == 45:
        i = i + 1
    c = 0
    if i < e:
        c = ld8(i)
    if c == 73 or c == 78:
        rt_raise(9, NONE)
        return NONE, 0, 0
    f = i
    v = 0
    big = 0
    while i < e and ld8(i) - 48 < 10:
        c = ld8(i) - 48
        if v > 214748364 or (v == 214748364 and c > 8):
            big = 1
        else:
            v = v * 10 + c
        i = i + 1
    if i == f or (i - f > 1 and ld8(f) == 48):
        rt_raise(5, NONE)
        return NONE, 0, 0
    nint = i - f
    f0 = f
    isf = 0
    ex = 0
    fs = i
    if i < e and ld8(i) == 46:
        isf = 1
        i = i + 1
        f = i
        fs = i
        while i < e and ld8(i) - 48 < 10:
            i = i + 1
        if i == f:
            rt_raise(5, NONE)
            return NONE, 0, 0
    fe = i
    if i < e and (ld8(i) | 32) == 101:
        isf = 1
        ex = 1
        i = i + 1
        if i < e and (ld8(i) == 43 or ld8(i) == 45):
            i = i + 1
        f = i
        while i < e and ld8(i) - 48 < 10:
            i = i + 1
        if i == f:
            rt_raise(5, NONE)
            return NONE, 0, 0
    setV(A_RP, i)
    if mk == 0:
        return s, i - s, isf
    if isf != 0 and ex == 0 and nint + fe - fs <= 15 and (fe - fs == 1 or ld8(fe - 1) != 48):
        z = 0
        while z < 4 and fs + z < fe and ld8(fs + z) == 48:
            z = z + 1
        if z < 4 or nint != 1 or ld8(f0) != 48:
            o = rt_alloc(24)
            st32(o, 0, T_FLOAT)
            st32(o + 16, s)
            st32(o + 20, i - s)
            return o, 0, 0
    neg = ld8(s) == 45
    if isf != 0 or big != 0 or (neg == 0 and v > 0x7FFFFFFF):
        rt_raise(9, NONE)
        return NONE, 0, isf
    if neg:
        v = 0 - v
    return v_int(v), 0, 0

def ap_jval(sb) -> 1:
    sp = 0
    need = 0
    while 1:
        if need != 0:
            ap_jws()
            if ap_jc() != 34:
                rt_raise(5, NONE)
                return NONE
            pk = ap_jstrval()
            ap_jexp(58)
            if V(EXC) != 0:
                return NONE
            st32(sb + sp * 8 - 4, pk)
            need = 0
        ap_jws()
        c = ap_jc()
        r = NONE
        push = 0
        if c == 34:
            r = ap_jstrval()
        elif c == 91:
            setV(A_RP, V(A_RP) + 1)
            r = v_list()
            ap_jws()
            if ap_jc() == 93:
                setV(A_RP, V(A_RP) + 1)
            else:
                push = 1
        elif c == 123:
            setV(A_RP, V(A_RP) + 1)
            r = v_dict()
            ap_jws()
            if ap_jc() == 125:
                setV(A_RP, V(A_RP) + 1)
            else:
                push = 2
        elif c == 116:
            ap_jlit(S("true"), 4)
            r = TRUE
        elif c == 102:
            ap_jlit(S("false"), 5)
            r = FALSE
        elif c == 110:
            ap_jlit(S("null"), 4)
        elif c == 45 or c - 48 < 10 or c == 73 or c == 78:
            r, x, y = ap_jnum(1)
        else:
            rt_raise(5, NONE)
        if V(EXC) != 0:
            return NONE
        if push != 0:
            if sp >= 127:
                rt_raise(5, NONE)
                return NONE
            st32(sb + sp * 8, r)
            sp = sp + 1
            if push == 2:
                need = 1
            continue
        att = 1
        while att != 0:
            if sp == 0:
                return r
            fr = sb + sp * 8 - 8
            cont = ld32(fr)
            if tag(cont) == T_LIST:
                v_push(cont, r)
            else:
                v_dset(cont, ld32(fr, 4), r)
            ap_jws()
            c = ap_jc()
            setV(A_RP, V(A_RP) + 1)
            if c == 44:
                if tag(cont) == T_DICT:
                    need = 1
                att = 0
            elif (c == 93 and tag(cont) == T_LIST) or (c == 125 and tag(cont) == T_DICT):
                sp = sp - 1
                r = cont
            else:
                rt_raise(5, NONE)
                return NONE

def v_from_json(p, n) -> 1:
    hs = V(HEND)
    nh = hs - 1024
    if nh < V(HP):
        rt_raise(10, NONE)
        return NONE
    setV(A_RP, p)
    setV(A_RE, p + n)
    setV(HEND, nh)
    r = ap_jval(nh)
    if V(EXC) == 0:
        ap_jws()
        if V(A_RP) != V(A_RE):
            rt_raise(5, NONE)
    setV(HEND, hs)
    if V(EXC) != 0:
        return NONE
    return r
'''

SRC2 = r'''
def ap_rcell(tc, sb) -> 1:
    ap_jws()
    c = ap_jc()
    if c == 110:
        ap_jlit(S("null"), 4)
        return NONE
    if tc == 9:
        return ap_jval(sb)
    if tc == 1:
        if c == 45 or c - 48 < 10:
            h, x, y = ap_jnum(1)
            if tag(h) == T_FLOAT:
                return rt_thr(4)
            return h
        rt_raise(4, NONE)
        return NONE
    if tc == 4:
        if c == 116:
            ap_jlit(S("true"), 4)
            return TRUE
        if c == 102:
            ap_jlit(S("false"), 5)
            return FALSE
        rt_raise(4, NONE)
        return NONE
    if tc == 3 and c != 34:
        s, l, isf = ap_jnum(0)
        return rt_mk_txt(T_DEC, s, l, 0)
    if tc == 0 or tc == 8:
        if c != 34:
            rt_raise(4, NONE)
            return NONE
        return ap_jstrval()
    if tc == 2:
        rt_raise(9, NONE)
        return NONE
    if c != 34:
        rt_raise(4, NONE)
        return NONE
    s, l, esc = ap_jscan()
    if V(EXC) != 0:
        return NONE
    if esc != 0:
        rt_raise(4, NONE)
        return NONE
    if tc == 3:
        return rt_mk_txt(T_DEC, s, l, 0)
    if tc != 5 or l < 19:
        return rt_mk_txt(T_DT, s, l, 0)
    o = rt_alloc(l + 20)
    w = o + 12
    cpy(w, s, 19)
    st8(w, 10, 84)
    w = w + 19
    i = 19
    if l > 19 and ld8(s + 19) == 46:
        i = 20
        k = 0
        nz = 0
        while i + k < l and ld8(s + i + k) - 48 < 10:
            if ld8(s + i + k) != 48:
                nz = 1
            k = k + 1
        if nz != 0:
            st8(w, 0, 46)
            w = w + 1
            m = k
            if m > 6:
                m = 6
            cpy(w, s + i, m)
            w = w + m
            while m < 6:
                st8(w, 0, 48)
                w = w + 1
                m = m + 1
        i = i + k
    cpy(w, s + i, l - i)
    w = w + l - i
    st32(o, 0, T_DT)
    st32(o, 4, w - o - 12)
    st32(o, 8, o + 12)
    return o

def v_rows(spec, ncols) -> 1:
    tp, tl, tn = ap_cell(0)
    if V(EXC) != 0:
        return NONE
    res = v_list()
    if tn != 0:
        return res
    hs = V(HEND)
    sb = hs - 1024
    if sb < V(HP):
        rt_raise(10, NONE)
        return NONE
    setV(HEND, sb)
    setV(A_RP, tp)
    setV(A_RE, tp + tl)
    keys = rt_alloc(ncols * 4 + 4)
    sc = spec
    i = 0
    while i < ncols:
        n = ld8(sc, 1)
        st32(keys + i * 4, v_lit(sc + 2, n))
        sc = sc + 2 + n
        i = i + 1
    ap_jexp(91)
    ap_jws()
    more = 1
    if ap_jc() == 93:
        setV(A_RP, V(A_RP) + 1)
        more = 0
    while more != 0 and V(EXC) == 0:
        ap_jexp(123)
        vals = rt_alloc(ncols * 4 + 4)
        d = rt_alloc(20)
        st32(d, 0, T_DICT)
        st32(d, 4, ncols)
        st32(d, 8, ncols)
        st32(d, 12, keys)
        st32(d, 16, vals)
        ap_jws()
        cells = 1
        if ap_jc() == 125:
            setV(A_RP, V(A_RP) + 1)
            cells = 0
        while cells != 0 and V(EXC) == 0:
            ap_jws()
            if ap_jc() != 34:
                rt_raise(5, NONE)
                break
            kp, kl, esc = ap_jscan()
            ap_jexp(58)
            sc = spec
            i = 0
            while i < ncols:
                n = ld8(sc, 1)
                if n == kl and meq(sc + 2, kp, kl):
                    break
                sc = sc + 2 + n
                i = i + 1
            if i == ncols or esc != 0:
                rt_raise(4, NONE)
                break
            st32(vals + i * 4, ap_rcell(ld8(sc), sb))
            ap_jws()
            c = ap_jc()
            setV(A_RP, V(A_RP) + 1)
            if c == 125:
                cells = 0
            elif c != 44:
                rt_raise(5, NONE)
        i = 0
        while i < ncols and V(EXC) == 0:
            if ld32(vals + i * 4) == 0:
                rt_raise(4, NONE)
            i = i + 1
        v_push(res, d)
        ap_jws()
        c = ap_jc()
        setV(A_RP, V(A_RP) + 1)
        if c == 93:
            more = 0
        elif c != 44:
            rt_raise(5, NONE)
    if V(EXC) == 0:
        ap_jws()
        if V(A_RP) != V(A_RE):
            rt_raise(5, NONE)
    setV(HEND, hs)
    if V(EXC) != 0:
        return NONE
    return res
'''


_CALL = r"[A-Za-z_]\w*(?:\([^()]*\))?"


def _small(src):
    """命令の列を小さくする書き換え (意味は同じ): rt_raise(n, NONE) → rt_thr(n) (値は捨てる)・条件の行の `x != 0` → `x`・`x == 0` → `not x`"""
    src = re.sub(r"rt_raise\((\d+), NONE\)", r"rt_thr(\1)", src)
    src = re.sub(r"rt_thr\((\d+)\)\n(\s+)return NONE\n", r"return rt_thr(\1)\n", src)          # rt_thr は NONE を返す
    out = []
    for ln in src.split("\n"):
        t = ln.lstrip()
        if t.startswith(("if ", "elif ", "while ")) and (" != 0" in ln or " == 0" in ln):
            ln = re.sub(r"(?<![\w)\]+*-])(%s) != 0\b" % _CALL, r"\1", ln)
            ln = re.sub(r"(?<![\w)\]+*-])(%s) == 0\b" % _CALL, r"not \1", ln)
        out.append(ln)
    return "\n".join(out)


def _src():
    out = []
    for s in (SRC, SRC2):
        s = s.replace("@VT@", repr(VT_TEXT)).replace("@ESC@", repr(ESC_TEXT)).replace("@BT@", repr(BT_TEXT)).replace("@CT@", repr(CT_TEXT)).replace("@CTN@", str(len(CT_ENT)))
        out.append(_small(s))
    return out


def sources():
    return _src()


def _sys_proc(L):
    """ap_sys(k, a, b, c) -> 1: DB・要求・応答の命令を 1 つの手続きに束ねる。
    k 0 = RESC (a = 列, b = dst, c = cap → len)・1 = REQ 2 (a = dst, b = cap → len)・5 = REQ 3 (要求の header の 1 つ = 冪等の鍵。a = dst, b = cap → len)・2 = CALLD (a = 式の番号, b = argv, c = 引数の数 → status)・3 = TXC (→ status)・4 = RESP (a = status, b = ptr, c = n・戻らない)"""
    p = L.defproc("ap_sys", 4, 1)
    p.args("k", "a", "b", "c")

    def br(kv, body, ret=True):
        def go():
            body()
            if ret:
                p.emit("pret")
        p.if_(("eq", "$k", kv), go)
    br(0, lambda: (p.ex("$a"), p.ex("$b"), p.ex("$c"), p.emit("resc")))
    br(1, lambda: (p.ex("$a"), p.ex("$b"), p.emit("req 2")))
    br(2, lambda: (p.ex("$a"), p.ex("$b"), p.ex("$c"), p.emit("calld")))
    br(5, lambda: (p.ex("$a"), p.ex("$b"), p.emit("req 3")))
    br(3, lambda: p.emit("txc"))
    br(4, lambda: (p.ex("$a"), p.ex("$b"), p.ex("$c"), p.emit("resp")), ret=False)
    p.ex(0)
    p.emit("pret")


def add(L):
    rvc.CONSTS.update(CONSTS)
    # ほかの署名 (A1 の file が先に定義していればそれを使う)
    try:
        from bled.lib import rvlib_core
        for s in rvlib_core.sources():
            rvc.register_sigs(s)
    except ModuleNotFoundError:
        pass
    for k, v in EXT_SIGS.items():
        rvc.SIG.setdefault(k, v)
    rvc.SIG["ap_sys"] = (4, 1)
    srcs = _src()
    for s in srcs:
        rvc.register_sigs(s)
    _sys_proc(L)
    for s in srcs:
        rvc.compile_defs(L, s)


def names():
    out = ["ap_sys"]
    for s in _src():
        out += [fd.name for fd in rvc._defs(s)]
    return out
