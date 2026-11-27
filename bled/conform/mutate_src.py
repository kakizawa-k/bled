# -*- coding: utf-8 -*-
"""mutate_src.py -- 契約と流れの JSON の、全部の葉と構造に、書き換えを機械で入れる (「書き換えた流れ / 契約と、元の binary」が鎖を通らない事を、全数で確かめる為)。

  enumerate_all(contract, figure)   戻り = [(どちら "contract" / "flow", 種類, 道 (key と番号の組), 足しの値)]。順は、決まっている (乱数を使わない)。
  apply(doc, mut)                   書き換えた写しを返す (元は変えない)。書き換えが、元と同じ物に成る時は None。
  is_note(mut)                      注記の欄 (reemit.NOTE_KEYS) の中身の書き換えか。
  run_one(item, mut, ctx)           書き換えた物と、元の binary を、鎖の入口 (chain.admit の全部の段) に入れる。戻り = {段: 状態}。

葉ごと: 文字列 = 1 字足す・1 字消す / 数 = +1・-1 / 真偽 = 反転 / null にする / key を消す・key の名前を変える / list の要素を消す・隣と入れ替える・重ねる。
構造: 段を消す・入れ替える・重ねる (list の要素の書き換えが、段の list にも掛かる)・then と else を入れ替える・条件を逆に・呼ぶ式を、契約の別の式に替える・引数の順を逆に。
"""
from __future__ import annotations

import json

from bled.conform.reemit import NOTE_KEYS

CALLS = ("rows", "write", "audit", "outbox", "enqueue")


def _walk(x, path, out, which, expr_keys):
    if isinstance(x, dict):
        for k in list(x):
            p = path + (k,)
            out.append((which, "delkey", p, None))
            out.append((which, "renkey", p, None))
            _leaf(x[k], p, out, which)
            _walk(x[k], p, out, which, expr_keys)
        if which == "flow" and x.get("op") == "if":
            out.append((which, "swap_then_else", path, None))
            out.append((which, "invert_cond", path, None))
    elif isinstance(x, list):
        for i in range(len(x)):
            p = path + (i,)
            out.append((which, "delitem", p, None))
            out.append((which, "dupitem", p, None))
            if i + 1 < len(x):
                out.append((which, "swapitem", p, None))
            _leaf(x[i], p, out, which)
            _walk(x[i], p, out, which, expr_keys)
        if which == "flow" and len(x) >= 3 and x[0] in CALLS and isinstance(x[1], str) and isinstance(x[2], list):
            for k in expr_keys:
                if k != x[1]:
                    out.append((which, "other_expr", path, k))
            if len(x[2]) >= 2:
                out.append((which, "reverse_args", path, None))


def _leaf(v, p, out, which):
    if isinstance(v, (dict, list)):
        return
    if isinstance(v, bool):
        out.append((which, "flip", p, None))
    elif isinstance(v, (int, float)):
        out.append((which, "num+1", p, None))
        out.append((which, "num-1", p, None))
    elif isinstance(v, str):
        out.append((which, "str+", p, None))
        if v:
            out.append((which, "str-", p, None))
    if v is not None:
        out.append((which, "null", p, None))


def enumerate_all(contract, figure):
    out = []
    keys = [e["key"] for e in contract.get("exprs", [])] + [g["key"] for g in contract.get("egress", []) or []] + [q["job"] for q in contract.get("enqueues", []) or []]
    _walk(contract, (), out, "contract", keys)
    _walk(figure, (), out, "flow", keys)
    return out


def is_note(mut):
    """注記の欄の中身 (注記の key の下の葉・注記の key を消す) の書き換えか。注記の key の名前を変える書き換えは、注記でない (知らない key に成る)。"""
    _w, kind, path, _x = mut
    if any(k in NOTE_KEYS for k in path[:-1]):
        return True
    return bool(path) and path[-1] in NOTE_KEYS and kind != "renkey"


def apply(doc, mut):
    _w, kind, path, extra = mut
    d = json.loads(json.dumps(doc))
    if kind in ("swap_then_else", "invert_cond", "other_expr", "reverse_args"):
        x = d
        for k in path:
            x = x[k]
        if kind == "swap_then_else":
            if x.get("then") == x.get("else"):
                return None
            x["then"], x["else"] = x.get("else"), x.get("then")
        elif kind == "invert_cond":
            c = x["cond"]
            if isinstance(c, list) and c and c[0] == "not":
                x["cond"] = c[1]
            elif isinstance(c, list) and len(c) >= 2 and c[0] == "cmp" and c[1] in ("==", "!="):
                c[1] = "!=" if c[1] == "==" else "=="
            else:
                x["cond"] = ["not", c]
        elif kind == "other_expr":
            x[1] = extra
        else:
            if x[2] == x[2][::-1]:
                return None
            x[2] = x[2][::-1]
        return d
    par = d
    for k in path[:-1]:
        par = par[k]
    k = path[-1]
    v = par[k]
    if kind == "delkey":
        del par[k]
    elif kind == "renkey":
        par[k + "_x"] = par.pop(k)
    elif kind == "delitem":
        del par[k]
    elif kind == "dupitem":
        par.insert(k, json.loads(json.dumps(v)))
    elif kind == "swapitem":
        if par[k] == par[k + 1]:
            return None
        par[k], par[k + 1] = par[k + 1], par[k]
    elif kind == "flip":
        par[k] = not v
    elif kind == "num+1":
        par[k] = v + 1
    elif kind == "num-1":
        par[k] = v - 1
    elif kind == "str+":
        par[k] = v + "x"
    elif kind == "str-":
        par[k] = v[:-1]
    elif kind == "null":
        par[k] = None
    else:
        raise ValueError(kind)
    return d


def run_one(item, mut, ctx, admit=None):
    """書き換えた契約 / 流れと、元の binary (item["raw"])・元の式の番号・部品の名前を、鎖の入口に入れる。戻り = {段: 状態} か None (書き換えが元と同じ)。"""
    from bled.chain import chain as C
    which = mut[0]
    try:
        d = apply(item["contract"] if which == "contract" else item["figure"], mut)
    except (KeyError, IndexError, TypeError):
        return None
    if d is None:
        return None
    it = dict(item)
    it["contract" if which == "contract" else "figure"] = d
    r = (admit or C.admit)(it, ctx)
    return {n: st for n, st, _m in r["stages"]}


def passes(stages, without=()):
    """鎖を通るか (全部の段が ok)。without = 外して見る段の名前 (足した段を外した版)。"""
    return all(st == "ok" for n, st in stages.items() if n not in without)
