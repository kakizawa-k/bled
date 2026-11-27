"""rvlib_core_t2.py -- A1 コアの tier 2 の手続きの source (rvlib_core.py が読み込む)。rvc.py の小さな言語。

手続き (tier 2):
  rt_deccmp rt_cmpv v_lt v_gt v_le v_ge v_float v_add v_neg v_setitem v_slice rt_sorted rt_bi2 v_builtin
  (rt_bi2 = int / dict / set / min / max / sum / any / all の本体 (enumerate / zip / reversed は 42 操作が使わないので exc 9)・v_builtin = 振り分けと小さい物)
"""

# 10 進 (DEC・または INT / BOOL) の text を (符号・整数部 (先頭の 0 を落とす)・小数部 (末尾の 0 を落とす)) に分ける。指数 (e / E) は exc 9
_PARSE = r'''
    if ld32(h@) != T_DEC and ld32(h@) != T_FLOAT:
        s0 = rt_sb_begin()
        rt_sb_int(rt_ival(h@))
        h@ = rt_sb_end(s0, T_DEC)
    p = sptr(h@)
    n = slen(h@)
    if ld32(h@) == T_FLOAT:
        p = ld32(h@, 16)
        n = ld32(h@, 20)
    i = 0
    while i < n:
        c = ld8(p + i)
        if c == 69 or c == 101:
            rt_raise(9, NONE)
        i += 1
    ng@ = 0
    i = 0
    if n > 0 and ld8(p) == 45:
        ng@ = 1
        i = 1
    elif n > 0 and ld8(p) == 43:
        i = 1
    ip@ = p + i
    while i < n and ld8(p + i) != 46:
        i += 1
    il@ = p + i - ip@
    while il@ > 0 and ld8(ip@) == 48:
        ip@ += 1
        il@ -= 1
    fp@ = p + i + 1
    fl@ = 0
    if i < n:
        fl@ = n - i - 1
    while fl@ > 0 and ld8(fp@ + fl@ - 1) == 48:
        fl@ -= 1
    if il@ == 0 and fl@ == 0:
        ng@ = 0
'''

_DECCMP = r'''
def rt_decparse(h) -> 5:
@PARSE@
    return ng, ip, il, fp, fl

def rt_deccmp(ha, hb) -> 1:
    nga, ipa, ila, fpa, fla = rt_decparse(ha)
    ngb, ipb, ilb, fpb, flb = rt_decparse(hb)
    if nga != ngb:
        if nga:
            return M1
        return 1
    c = 0
    seg = 0
    while seg < 2 and c == 0:
        pa = ipa
        la = ila
        pb = ipb
        lb = ilb
        if seg:
            pa = fpa
            la = fla
            pb = fpb
            lb = flb
        elif la != lb:
            c = 1
            if la < lb:
                c = M1
        m = la
        if lb < m:
            m = lb
        i = 0
        while i < m and c == 0:
            x = ld8(pa + i)
            y = ld8(pb + i)
            if x != y:
                c = 1
                if x < y:
                    c = M1
            i += 1
        if seg and c == 0 and la != lb:
            c = 1
            if la < lb:
                c = M1
        seg += 1
    if nga:
        c = 0 - c
    return c
'''.replace("@PARSE@", _PARSE.replace("@", "").replace("h = rt_sb_end", "h = rt_sb_end"))

_NOARG = sum(1 << x for x in (2, 3, 4, 5, 6, 7, 8, 16, 20))     # 引数が無くてよい builtin の id

SRC2 = _DECCMP + r'''
def rt_cmpv(a, b) -> 1:
    if ld32(a) == T_LIST and ld32(b) == T_LIST:
        n = ld32(a, 4)
        m = ld32(b, 4)
        i = 0
        while i < n and i < m:
            x = lget(a, i)
            y = lget(b, i)
            if ISCONT(x) or ISCONT(y):
                if ISCONT(x) and ISCONT(y):
                    rt_raise(9, NONE)
                else:
                    rt_raise(4, NONE)
                return 3
            if rt_eqs(x, y) == 0:
                break
            i += 1
        if i >= n or i >= m:
            if n == m:
                return 0
            if n < m:
                return M1
            return 1
        a = x
        b = y
    ta = ld32(a)
    tb = ld32(b)
    if ta == T_FLOAT or tb == T_FLOAT:
        if ta == T_DEC or tb == T_DEC:
            rt_raise(9, NONE)
            return 3
        if (ISNUM(a) or ta == T_FLOAT) and (ISNUM(b) or tb == T_FLOAT):
            return rt_deccmp(a, b)
    if ISNUM(a) and ISNUM(b):
        if ISINT(a) and ISINT(b):
            x = rt_ival(a)
            y = rt_ival(b)
            if x == y:
                return 0
            if lts(x, y):
                return M1
            return 1
        return rt_deccmp(a, b)
    if ta == tb and (ta == T_STR or ta == T_DT):
        la = slen(a)
        lb = slen(b)
        pa = sptr(a)
        pb = sptr(b)
        m = la
        if lb < m:
            m = lb
        i = 0
        while i < m:
            x = ld8(pa + i)
            y = ld8(pb + i)
            if x != y:
                if x < y:
                    return M1
                return 1
            i += 1
        if la == lb:
            return 0
        if la < lb:
            return M1
        return 1
    rt_raise(4, NONE)
    return 3

def v_lt(a, b) -> 1:
    return rt_cmpv(a, b) == M1

def v_gt(a, b) -> 1:
    return rt_cmpv(a, b) == 1

def v_le(a, b) -> 1:
    r = rt_cmpv(a, b)
    return r == M1 or r == 0

def v_ge(a, b) -> 1:
    r = rt_cmpv(a, b)
    return r == 1 or r == 0

def v_float(x) -> 1:
    return rt_thr(9)

def v_flit(p, n) -> 1:
    o = rt_alloc(24)
    st32(o, T_FLOAT)
    st32(o + 16, p)
    st32(o + 20, n)
    return o

def rt_fmk(s) -> 1:
    t = rt_sb_end(s, T_STR)
    return v_flit(sptr(t), slen(t))

def rt_fneg(a, flip) -> 1:
    p = ld32(a, 16)
    n = ld32(a, 20)
    if n == 0:
        return rt_thr(9)
    neg = ld8(p) == 45
    if flip == 0:
        if neg == 0:
            return a
        return v_flit(p + 1, n - 1)
    if neg:
        return v_flit(p + 1, n - 1)
    s = rt_sb_begin()
    rt_sb_c(45)
    rt_sb_put(p, n)
    return rt_fmk(s)

def rt_ftext(p, n, ws) -> 1:
    i = 0
    e = n
    if ws:
        while i < e and WS(ld8(p + i)):
            i += 1
        while e > i and WS(ld8(p + e - 1)):
            e -= 1
    ng = 0
    if i < e and (ld8(p + i) == 45 or ld8(p + i) == 43):
        ng = ld8(p + i) == 45
        i += 1
    ip = p + i
    while i < e and ld8(p + i) - 48 < 10:
        i += 1
    il = p + i - ip
    fp = p + i
    fl = 0
    if i < e and ld8(p + i) == 46:
        i += 1
        fp = p + i
        while i < e and ld8(p + i) - 48 < 10:
            i += 1
        fl = p + i - fp
    if i < e:
        c = ld8(p + i)
        if c == 95:
            return rt_thr(9)
        c = c | 32
        if c == 101:
            return rt_thr(9)
        if il == 0 and fl == 0 and (c == 105 or c == 110):
            return rt_thr(9)
        return rt_thr(5)
    if il == 0 and fl == 0:
        return rt_thr(5)
    while il > 0 and ld8(ip) == 48:
        ip += 1
        il -= 1
    while fl > 0 and ld8(fp + fl - 1) == 48:
        fl -= 1
    lead = 0
    if il == 0:
        while lead < fl and ld8(fp + lead) == 48:
            lead += 1
        if lead >= 4:
            return rt_thr(9)
    if il + fl - lead > 15:
        return rt_thr(9)
    s = rt_sb_begin()
    if ng:
        rt_sb_c(45)
    if il == 0:
        rt_sb_c(48)
    else:
        rt_sb_put(ip, il)
    rt_sb_c(46)
    if fl == 0:
        rt_sb_c(48)
    else:
        rt_sb_put(fp, fl)
    return rt_fmk(s)

def rt_float_cvt(a) -> 1:
    if a == 0:
        return v_flit(S("0.0"), 3)
    t = ld32(a)
    if t == T_FLOAT:
        return a
    if ISINT(a):
        s = rt_sb_begin()
        rt_sb_int(rt_ival(a))
        rt_sb_put(S(".0"), 2)
        return rt_fmk(s)
    if t == T_STR:
        return rt_ftext(sptr(a), slen(a), 1)
    if t == T_DEC:
        return rt_ftext(sptr(a), slen(a), 0)
    return rt_thr(4)

def rt_round(args) -> 1:
    a = ARG(args, 0)
    nd = ARG(args, 1)
    if a == 0 or ld32(args, 4) > 2:
        return rt_thr(4)
    k = 0
    has = 0
    if nd != 0 and ld32(nd) != T_NONE:
        if ISINT(nd) == 0:
            return rt_thr(4)
        k = rt_ival(nd)
        has = 1
        if lts(k, 0):
            return rt_thr(9)
    t = ld32(a)
    if ISINT(a):
        return v_int(rt_ival(a))
    if t != T_FLOAT:
        if t == T_DEC:
            return rt_thr(9)
        return rt_thr(4)
    ng, ip, il, fp, fl = rt_decparse(a)
    if V(EXC):
        return NONE
    if has and fl <= k:
        return a
    if has == 0 or k == 0:
        up = 0
        if fl > 0:
            d = ld8(fp) - 48
            if d > 5 or (d == 5 and fl > 1):
                up = 1
            elif d == 5:
                if il > 0:
                    up = (ld8(ip + il - 1) - 48) & 1
        v = 0
        i = 0
        while i < il:
            j = ld8(ip + i) - 48
            if v > (0x7FFFFFFF - j) // 10:
                return rt_thr(9)
            v = v * 10 + j
            i += 1
        if v + up > 0x7FFFFFFF:
            return rt_thr(9)
        v += up
        if has:
            s = rt_sb_begin()
            if ng:
                rt_sb_c(45)
            rt_sb_int(v)
            rt_sb_put(S(".0"), 2)
            return rt_fmk(s)
        if ng:
            v = 0 - v
        return v_int(v)
    d = ld8(fp + k) - 48
    up = 0
    if d > 5 or (d == 5 and fl > k + 1):
        up = 1
    elif d == 5:
        return rt_thr(9)
    m = il + k
    b = rt_alloc(m + 1)
    st8(b, 48)
    cpy(b + 1, ip, il)
    cpy(b + 1 + il, fp, k)
    i = m
    while up and i > 0:
        c = ld8(b + i)
        if c == 57:
            st8(b + i, 48)
            i -= 1
        else:
            st8(b + i, c + 1)
            up = 0
    if up:
        st8(b, 49)
    s = rt_sb_begin()
    if ng:
        rt_sb_c(45)
    z = 0
    while z < il and ld8(b + z) == 48:
        z += 1
    if z == il + 1 or z > il:
        rt_sb_c(48)
    else:
        rt_sb_put(b + z, il + 1 - z)
    rt_sb_c(46)
    e = il + 1 + k
    while e > il + 1 and ld8(b + e - 1) == 48:
        e -= 1
    if e == il + 1:
        rt_sb_c(48)
    else:
        rt_sb_put(b + il + 1, e - il - 1)
    return rt_fmk(s)

def v_add(a, b) -> 1:
    ta = ld32(a)
    tb = ld32(b)
    if ISINT(a) and ISINT(b):
        x = rt_ival(a)
        y = rt_ival(b)
        r = x + y
        if ((x ^ r) & (y ^ r)) >> 31:
            rt_raise(9, NONE)
            return v_int(0)
        return v_int(r)
    if ta == T_STR and tb == T_STR:
        s = rt_sb_begin()
        rt_sb_put(sptr(a), slen(a))
        rt_sb_put(sptr(b), slen(b))
        return rt_sb_end(s, T_STR)
    if ta == T_LIST and tb == T_LIST:
        s = rt_lcopy(a, T_LIST)
        n = ld32(b, 4)
        i = 0
        while i < n:
            v_push(s, lget(b, i))
            i += 1
        return s
    if (ISNUM(a) or ta == T_FLOAT) and (ISNUM(b) or tb == T_FLOAT):
        return rt_thr(9)
    return rt_thr(4)

def v_neg(a) -> 1:
    t = ld32(a)
    if t == T_BOOL or t == T_INT:
        x = rt_ival(a)
        if x == SIGN:
            rt_raise(9, NONE)
            return v_int(0)
        return v_int(0 - x)
    if t == T_DEC:
        p = sptr(a)
        n = slen(a)
        s = rt_sb_begin()
        if n > 0 and ld8(p) == 45:
            rt_sb_put(p + 1, n - 1)
        else:
            rt_sb_c(45)
            rt_sb_put(p, n)
        return rt_sb_end(s, T_DEC)
    if t == T_FLOAT:
        return rt_fneg(a, 1)
    return rt_thr(4)

def v_setitem(o, k, v):
    t = ld32(o)
    if t == T_DICT:
        v_dset(o, k, v)
    elif t == T_LIST:
        if ISINT(k) == 0:
            rt_raise(4, NONE)
            return
        i = rt_norm_idx(k, ld32(o, 4))
        if i == NO_VAL:
            rt_raise(3, NONE)
            return
        lset(o, i, v)
    else:
        rt_raise(4, NONE)

def v_slice(o, s, e) -> 1:
    t = ld32(o)
    if t != T_STR and t != T_LIST:
        return rt_thr(4)
    p = 0
    n = 0
    if t == T_STR:
        p = sptr(o)
        n = slen(o)
        L = rt_u8count(p, n)
    else:
        L = ld32(o, 4)
    a = 0
    b = L
    k = 0
    while k < 2:
        h = s
        i = 0
        if k:
            h = e
            i = L
        if ld32(h) != T_NONE:
            if ISINT(h) == 0:
                rt_raise(4, NONE)
            else:
                i = rt_ival(h)
                if lts(i, 0):
                    i += L
                    if lts(i, 0):
                        i = 0
                if gts(i, L):
                    i = L
        if k:
            b = i
        else:
            a = i
        k += 1
    if V(EXC):
        return NONE
    if b < a:
        b = a
    if t == T_STR:
        oa = rt_u8off(p, n, a)
        ob = rt_u8off(p, n, b)
        return v_str(p + oa, ob - oa)
    r = rt_mk_seq(T_LIST, b - a)
    while a < b:
        v_push(r, lget(o, a))
        a += 1
    return r

def rt_sorted(src, keys, rev) -> 1:
    n = ld32(src, 4)
    kp = ld32(src, 12)
    if keys != 0 and ld32(keys) != T_NONE:
        if ld32(keys) != T_LIST or ld32(keys, 4) != n:
            return rt_thr(5)
        kp = ld32(keys, 12)
    a = rt_alloc((n << 2) + 4)
    b = rt_alloc((n << 2) + 4)
    i = 0
    while i < n:
        st32(a + (i << 2), i)
        i += 1
    w = 1
    while w < n:
        lo = 0
        while lo < n:
            mid = lo + w
            if mid > n:
                mid = n
            hi = lo + (w << 1)
            if hi > n:
                hi = n
            l = lo
            r = mid
            k = lo
            while l < mid and r < hi:
                kl = ld32(kp + (ld32(a + (l << 2)) << 2))
                kr = ld32(kp + (ld32(a + (r << 2)) << 2))
                if rev:
                    tr = rt_cmpv(kl, kr) == M1
                else:
                    tr = rt_cmpv(kr, kl) == M1
                if tr:
                    st32(b + (k << 2), ld32(a + (r << 2)))
                    r += 1
                else:
                    st32(b + (k << 2), ld32(a + (l << 2)))
                    l += 1
                k += 1
            while l < mid:
                st32(b + (k << 2), ld32(a + (l << 2)))
                l += 1
                k += 1
            while r < hi:
                st32(b + (k << 2), ld32(a + (r << 2)))
                r += 1
                k += 1
            lo += w << 1
        t = a
        a = b
        b = t
        w = w << 1
    if V(EXC):
        return NONE
    r = rt_mk_seq(T_LIST, n)
    i = 0
    while i < n:
        v_push(r, lget(src, ld32(a + (i << 2))))
        i += 1
    return r

def rt_bi2(bid, args) -> 1:
    a = ARG(args, 0)
    if bid == 2:
        if a == 0:
            return v_int(0)
        if ld32(args, 4) > 1:
            return rt_thr(9)
        t = ld32(a)
        if ISINT(a):
            return v_int(rt_ival(a))
        if t != T_STR and t != T_DEC and t != T_FLOAT:
            return rt_thr(4)
        p = sptr(a)
        n = slen(a)
        if t == T_FLOAT:
            p = ld32(a, 16)
            n = ld32(a, 20)
        i = 0
        e = n
        if t == T_STR:
            while i < e and WS(ld8(p + i)):
                i += 1
            while e > i and WS(ld8(p + e - 1)):
                e -= 1
        else:
            e = 0
            while e < n and ld8(p + e) != 46:
                e += 1
        neg = 0
        c = 0
        if i < e:
            c = ld8(p + i)
        if c == 45 or c == 43:
            neg = c == 45
            i += 1
        m = 0x7FFFFFFF + neg
        v = 0
        ov = 0
        st = 1
        if i >= e and t == T_STR:
            st = 0
        while i < e:
            j = ld8(p + i) - 48
            if j >= 10:
                st = 0
                break
            if v > (m - j) // 10:
                ov = 1
            else:
                v = v * 10 + j
            i += 1
        if st == 0 and (t == T_DEC or t == T_FLOAT):
            return rt_thr(9)
        if st == 0:
            return rt_thr(5)
        if ov:
            return rt_thr(9)
        if neg:
            v = 0 - v
        return v_int(v)
    if bid == 7:
        if a == 0:
            return v_dict()
        if ld32(a) == T_DICT:
            r = v_dict()
            n = ld32(a, 4)
            i = 0
            while i < n:
                v_dset(r, dkey(a, i), dval(a, i))
                i += 1
            return r
        l = v_iter(a)
        if V(EXC):
            return NONE
        r = v_dict()
        n = ld32(l, 4)
        i = 0
        while i < n:
            x = v_iter(lget(l, i))
            if V(EXC):
                return NONE
            if ld32(x, 4) != 2:
                return rt_thr(5)
            v_dset(r, lget(x, 0), lget(x, 1))
            i += 1
        return r
    if bid == 8:
        r = rt_mk_seq(T_SET, 4)
        if a == 0:
            return r
        l = v_iter(a)
        if V(EXC):
            return NONE
        n = ld32(l, 4)
        i = 0
        while i < n:
            x = lget(l, i)
            if v_in(x, r) == 0:
                v_push(r, x)
            i += 1
        return r
    if bid == 10 or bid == 11:
        m = 1
        if bid == 10:
            m = M1
        if ld32(args, 4) == 1:
            l = v_iter(a)
            if V(EXC):
                return NONE
        else:
            l = args
        n = ld32(l, 4)
        if n == 0:
            return rt_thr(5)
        v = lget(l, 0)
        i = 1
        while i < n:
            x = lget(l, i)
            if rt_cmpv(x, v) == m:
                v = x
            i += 1
        if V(EXC):
            return NONE
        return v
    l = v_iter(a)
    if V(EXC):
        return NONE
    n = ld32(l, 4)
    i = 0
    if bid == 12:
        v = ARG(args, 1)
        if v == 0:
            v = v_int(0)
        while i < n and V(EXC) == 0:
            v = v_add(v, lget(l, i))
            i += 1
        return v
    if bid == 13 or bid == 14:
        while i < n:
            m = v_truthy(lget(l, i))
            if bid == 14 and m == 0:
                return FALSE
            if bid == 13 and m:
                return TRUE
            i += 1
        return v_bool(bid == 14)
    return rt_thr(5)

def v_builtin(bid, args) -> 1:
    a = ARG(args, 0)
    if V(EXC) == 0 and a == 0 and TAGIN(bid, @NOARG@) == 0:
        return rt_thr(4)
    if bid == 1:
        t = v_leni(a)
        if V(EXC):
            return NONE
        return v_int(t)
    if bid == 3:
        if ld32(args, 4) > 1:
            return rt_thr(4)
        return rt_float_cvt(a)
    if bid == 19:
        return rt_round(args)
    if bid == 4:
        if a == 0:
            return v_lit(LIBL, 0)
        return v_str_of(a)
    if bid == 5:
        if a == 0:
            return FALSE
        return v_bool(v_truthy(a))
    if bid == 6 or bid == 20:
        if a == 0:
            return v_list()
        l = v_iter(a)
        if V(EXC):
            return NONE
        return rt_lcopy(l, T_LIST)
    if bid == 9:
        l = v_iter(a)
        if V(EXC):
            return NONE
        k = ARG(args, 2)
        if k:
            k = v_truthy(k)
        return rt_sorted(l, ARG(args, 1), k)
    if bid == 18:
        t = ld32(a)
        if ISINT(a):
            if lts(rt_ival(a), 0):
                return v_neg(a)
            return v_int(rt_ival(a))
        if t == T_DEC:
            if slen(a) > 0 and ld8(sptr(a)) == 45:
                return v_neg(a)
            return a
        if t == T_FLOAT:
            return rt_fneg(a, 0)
        return rt_thr(4)
    if bid == 21:
        stk = 0
        if ISCONT(a):
            stk = rt_alloc(264)
        s = rt_sb_begin()
        if stk:
            rt_repr_cont(a, stk)
        else:
            rt_sb_scalar(a, 1)
        return rt_sb_end(s, T_STR)
    if bid == 2 or bid == 7 or bid == 8 or (bid >= 10 and bid <= 14):
        return rt_bi2(bid, args)
    return rt_thr(9)
'''.replace("@NOARG@", hex(_NOARG))
