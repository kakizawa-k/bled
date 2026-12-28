# -*- coding: utf-8 -*-
"""役の確かめ (式を呼ぶ所での強制) を、契約から出す、ただ 1 つの場所。

契約の式の roles (その式を呼んでよい役) は、流れに書かせない。出し手 (bled.emit.emit) が、その式を呼ぶ段の手前に、
「券の役の一覧に、roles のどれかが在る」の確かめを、ここの関数から出す (落ちたら、役の門と同じ 403 の応答)。
道ごとの突き合わせの読み手 (bled.flow.figcodec の Dec) も、同じ関数から、同じ確かめを読む。参照の実行系・機械語の実行系は、出た binary をそのまま動かす。
流れが何を書いても (役の調べを消しても・逆にしても・定数にしても)、式を呼ぶ機械語の手前に、この確かめが在る。

券の役は、手続きの入口 (流れの最初の段の前) で 1 回だけ読み、名前が NUL で始まる隠しの欄に置く (流れの局所の名前は、NUL で始められない: 出し手が断る)。
["ctx"] が返す値を、流れが setitem で書き換えても、確かめが読む欄は変わらない。"""
from __future__ import annotations

ROLES = "roles"                                                  # 券の役の一覧の欄の名前 (共通の表の式 c.ctx の列。JSON の list)。出し手・共有の部品・試験は、ここから取る
CALL_KINDS = ("rows", "write", "outbox", "enqueue", "audit")     # 契約の式を呼ぶ、流れの式の種類
HIDDEN = "\0role:"                                                # 隠しの欄の名前の頭 (+ 役の名前)。入口で「券の役に、その役が在るか」を 1 回だけ置く


def ctx_roles_error(common):
    """共通の表の式 c.ctx が、役の一覧 (ROLES・型 json) を列に持たなければ、その訳 (持てば None)。役を持つ契約を出す前に、出し手が確かめる。"""
    e = next((x for x in (common or {}).get("exprs", []) if x.get("key") == "ctx"), None)
    if e is None:
        return "the common table has no expression ctx"
    cols, types = e.get("cols") or [], e.get("col_types") or []
    if ROLES not in cols or cols.index(ROLES) >= len(types) or types[cols.index(ROLES)] != "json":
        return "the common expression ctx has no column %r of type json (the roles of the ticket as a list); it has %r" % (ROLES, list(zip(cols, types)))
    return None


def expr_roles(contract):
    """{式の key: 役の一覧 (並べた物)}。roles を宣言した式だけ。"""
    return {e["key"]: sorted(set(e["roles"])) for e in contract.get("exprs", []) if e.get("roles")}


def all_roles(contract):
    return sorted({r for rs in expr_roles(contract).values() for r in rs})


def expr_key(contract, kind, name):
    """流れの式が名指す物から、契約の式の key (outbox は egress の key・enqueue は job の名前で引く。出し手の expr_key と同じ)。"""
    if kind == "outbox":
        return next((g["expr"] for g in contract.get("egress", []) if g.get("key") == name), name)
    if kind == "enqueue":
        return next((q["expr"] for q in contract.get("enqueues", []) if q.get("job") == name), name)
    return name


def called(contract, x, out=None):
    """流れの式 (JSON の入れ子) が呼ぶ、契約の式の key (出る順・重なりなし)。中の段 (op を持つ dict) には入らない: その段の手前で、別に確かめる。"""
    if out is None:
        out = []
    if isinstance(x, list):
        if len(x) > 1 and isinstance(x[0], str) and x[0] in CALL_KINDS and isinstance(x[1], str):
            k = expr_key(contract, x[0], x[1])
            if k not in out:
                out.append(k)
        for y in x:
            called(contract, y, out)
    elif isinstance(x, dict) and "op" not in x:
        for y in x.values():
            called(contract, y, out)
    return out


def guards(contract, step):
    """段 step が (中の段を除いて) 呼ぶ式のうち、roles を持つ物: [(式の key, 役の一覧)]。出し手と読み手が、この並びのとおりに、段の手前に確かめを置く。"""
    roles = expr_roles(contract)
    if not roles or not isinstance(step, dict):
        return []
    keys = []
    for v in step.values():
        called(contract, v, keys)
    return [(k, roles[k]) for k in keys if k in roles]


def deny(common, roles):
    """確かめに落ちた時の応答 (状態 code・error code・文言)。役の門が断る時と同じ表から。"""
    dn = common["gate_kinds"]["role"]["deny"][0]
    return dn["status"], dn["code"], common["texts"][dn["text"][2:]]["s"].replace("{0}", "[" + ", ".join(repr(x) for x in roles) + "]")


def reserved_names(figure):
    """流れの中の、NUL で始まる文字列 (隠しの欄の名前に届き得る物)。在れば、出し手が断る。"""
    bad = []

    def walk(x):
        if isinstance(x, str):
            if x.startswith("\0"):
                bad.append(x)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for k, y in x.items():
                walk(k)
                walk(y)
    walk(figure)
    return bad
