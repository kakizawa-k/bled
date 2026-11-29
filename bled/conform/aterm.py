# -*- coding: utf-8 -*-
"""aterm.py — 口の binary の側と、契約と図の側が、同じ言葉で「道」を書く為の、共通の部品。

道 = 並び (atom の列) + 終わり方。atom:
  ("if", 条件, 真か)            分かれ (条件は、否定を外した形。真か = その条件が成り立った側か)
  ("loop", 繰り返す物, 入ったか)  繰り返し (0 回か、1 回入るか。2 回目以降は追わない)
  ("gate", 門の番号, 通ったか)
  ("call", 使い方, 式の key, 引数, 列の表)   式の呼び出し (使い方 = rows / exec / run)
  ("pcall", 手続き, 引数)・("meth", 名前, 相手, 引数)・("setitem", 相手, key, 値)
  ("err", 状態 code, error code, 文言, details)・("err0", …)・("raise", 種類, 値)・("check",)
値 (A) は、入れ子の組。入れ物 (list・dict) は、作っている間は Obj で持ち、atom に書く時に凍らせる。
"""
from __future__ import annotations


class NotModeled(Exception):
    """この検査が、まだ読めない形。何が要るかを、文で持つ。"""


class Budget(Exception):
    pass


class Obj:
    """作っている途中の入れ物 (list か dict)。"""
    __slots__ = ("kind", "items")

    def __init__(self, kind, items=None):
        self.kind = kind
        self.items = list(items or [])


_PRIM = (int, str, bool, type(None))


def freeze(a):
    if type(a) in _PRIM:
        return a
    if isinstance(a, Obj):
        if a.kind == "list":
            return ("list", tuple(freeze(x) for x in a.items))
        return ("dict", tuple((freeze(k), freeze(v)) for k, v in a.items))
    if isinstance(a, tuple):
        return tuple(x if type(x) in _PRIM else freeze(x) for x in a)
    if isinstance(a, list):
        return tuple(x if type(x) in _PRIM else freeze(x) for x in a)
    if isinstance(a, float):
        return ("cf", repr(a))
    return a


def const(v):
    if isinstance(v, float):
        return ("cf", repr(v))
    return ("c", v)


class Decider:
    """分かれの向きを、前もって決めた列で流す。列の先は、いつも 0 番 (最初の選び方) を取り、選べた数を覚える。"""

    def __init__(self, prefix):
        self.prefix = list(prefix)
        self.taken = []
        self.arity = []

    def choose(self, n):
        i = len(self.taken)
        c = self.prefix[i] if i < len(self.prefix) else 0
        if c >= n:
            raise NotModeled("分かれの向きの列が、流れと合わない")
        self.taken.append(c)
        self.arity.append(n)
        return c


def enumerate_paths(run, budget=4000):
    """run(decider) → (atom の組, 終わり方)。分かれの全部の向きを、深さ優先で流す。戻り = [(向きの列, atom の組, 終わり方)]。"""
    out, stack = [], [[]]
    while stack:
        prefix = stack.pop()
        d = Decider(prefix)
        atoms, end = run(d)
        out.append((tuple(d.taken), atoms, end))
        if len(out) > budget:
            raise Budget("道が %d 本を超えた" % budget)
        for i in range(len(d.taken) - 1, len(prefix) - 1, -1):
            for alt in range(d.arity[i] - 1, d.taken[i], -1):
                stack.append(d.taken[:i] + [alt])
    out.sort(key=lambda x: x[0])
    return out


def rename_procs(paths, order=None):
    """道の中の ("pcall", 手続き, …) と ("pcallres", 手続き, …) の「手続き」を、初めて出た順の番号に付け替える。戻り = (道, 付け替えの表)。"""
    order = {} if order is None else order

    def ren(a):
        if isinstance(a, tuple):
            if len(a) >= 2 and a[0] in ("pcall", "pcallres") and not (isinstance(a[1], tuple) and a[1][:1] == ("#",)):
                if a[1] not in order:
                    order[a[1]] = ("#", len(order))
                return (a[0], order[a[1]]) + tuple(ren(x) for x in a[2:])
            return tuple(ren(x) for x in a)
        return a
    out = [(dec, ren(atoms), ren(end)) for dec, atoms, end in paths]
    return out, order
