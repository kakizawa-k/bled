# -*- coding: utf-8 -*-
"""ed25519_ref.py -- Ed25519 (RFC 8032) の、python だけの参照の実装 (遅い・試験と、依存の無い確かめの為)。"""
import hashlib

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
I = pow(2, (P - 1) // 4, P)


def _inv(x):
    return pow(x, P - 2, P)


def _xrecover(y):
    xx = (y * y - 1) * _inv(D * y * y + 1) % P
    x = pow(xx, (P + 3) // 8, P)
    if (x * x - xx) % P:
        x = x * I % P
    return P - x if x & 1 else x


BY = 4 * _inv(5) % P
B = (_xrecover(BY), BY, 1, _xrecover(BY) * BY % P)


def _add(p, q):
    a = (p[1] - p[0]) * (q[1] - q[0]) % P
    b = (p[1] + p[0]) * (q[1] + q[0]) % P
    c = 2 * p[3] * q[3] * D % P
    d = 2 * p[2] * q[2] % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _mul(s, p):
    q = (0, 1, 1, 0)
    while s:
        if s & 1:
            q = _add(q, p)
        p = _add(p, p)
        s >>= 1
    return q


def _enc(p):
    zi = _inv(p[2])
    x, y = p[0] * zi % P, p[1] * zi % P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _dec(s):
    if len(s) != 32:
        raise ValueError("長さ")
    y = int.from_bytes(s, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    if y >= P:
        raise ValueError("点でない")
    x = _xrecover(y)
    if (x * x - (y * y - 1) * _inv(D * y * y + 1)) % P:
        raise ValueError("点でない")
    if x & 1 != sign:
        x = P - x
    return (x, y, 1, x * y % P)


def _h(m):
    return int.from_bytes(hashlib.sha512(m).digest(), "little")


def _expand(seed):
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def publickey(seed):
    return _enc(_mul(_expand(seed)[0], B))


def sign(seed, msg):
    a, prefix = _expand(seed)
    pk = _enc(_mul(a, B))
    r = _h(prefix + msg) % L
    rr = _enc(_mul(r, B))
    s = (r + _h(rr + pk + msg) * a) % L
    return rr + s.to_bytes(32, "little")


def verify(pk, msg, sig):
    if len(sig) != 64 or len(pk) != 32:
        return False
    try:
        a = _dec(pk)
        r = _dec(sig[:32])
    except ValueError:
        return False
    s = int.from_bytes(sig[32:], "little")
    if s >= L:
        return False
    h = _h(sig[:32] + pk + msg) % L
    lhs = _mul(s, B)
    rhs = _add(r, _mul(h, a))
    return (lhs[0] * rhs[2] - rhs[0] * lhs[2]) % P == 0 and (lhs[1] * rhs[2] - rhs[1] * lhs[2]) % P == 0
