# -*- coding: utf-8 -*-
"""bundle.py — 「載せる物」の 1 つの束 (bundle) を、決まった形で作る。判 (seal) は、この束の SHA-256 に押す。

束 = 実行系のデータの 1 区画 (経路の表 + 経路の文字列 + 口の binary + 許可の表) を、そのままの並びで 1 つにした物。
  [経路の表: 32 byte × (経路の数 + 1)]  [経路の文字列]  [口の binary (8 byte 境界)]  [許可の表: 8 byte × 行 + 8 byte の 0]
経路の表の 1 行 = <IIIIIII4x (method の符号・経路の長さ・経路の文字列の位置・binary の長さ・binary の位置・口の id・flags)。位置は、束の先頭からの差。
経路の表も許可の表も、**契約から作る** (binary の申告から作らない)。共有の口 (どの経路にも合わなかった時の口) は、契約を持たないので、
式は共通の式 (共通の表の exprs) だけを許す (束を作る時に確かめる)。
製品の語を持たない。
"""
from __future__ import annotations

import struct

from bled.i18n import t

METHOD_CODE = {"GET": 1, "POST": 2, "DELETE": 3, "PUT": 4, "PATCH": 5}
ANY, PREFIX = 0xFFFFFFFF, 2


def route_rows(entries):
    """entries = [(contract, name)] + 共有の口 (None, name, 前置)。戻り = [(method の符号, 前置 bytes, 口の名前, flags)] (並びは決まっている)。"""
    groups = {}
    shared = []
    for e in entries:
        if e[0] is None:
            # 契約を持たない binary (共有の口) は、束に入れない: 今の正本から出し直して比べる事が出来ない (検査を何も通っていない binary が、封の束に入る口に成っていた)
            raise ValueError(t("a binary without a contract (shared mouth %s) cannot enter a bundle: nothing can re-emit it from a source [fix: remove the store's shared directory; every mouth needs a contract and a flow]",
                               "契約を持たない binary (共有の口 %s) は、束に入らない: 正本から出し直して比べられない [直し方: store の shared の dir を消す。口は、どれも契約と流れが要る]") % (e[1],))
        c, name = e                                         # (同じ名前・同じ経路の重なりは、ここでは見ない: 束を作る seal.store_to_bundle が、必ず 1 対 1 の対応の表 onemap を通る)
        method, pattern = c["trigger"]["method"], c["trigger"]["path"]
        from bled.chain import onemap as ONEMAP
        # 行の経路は、経路の型の全体 (決まった語はそのまま・引数は 1 byte の印)。実行系は、これをそのまま照合する (規則は onemap の 1 か所: wire・match_wire)。
        # 前置だけで振り分けると、/notes/{id} と /notes/{id}/x が同じ行に成り、並びで、片方に届かなく成る
        w = ONEMAP.wire(pattern)
        flags = ONEMAP.F_PATTERN if bytes([ONEMAP.WILD]) in w else 0
        groups.setdefault((w, flags), []).append((method, name))
    rows = []
    for (w, flags), lst in sorted(groups.items()):
        if len(lst) == 1:
            rows.append((ANY, w, lst[0][1], flags))
        else:
            for method, name in lst:
                rows.append((METHOD_CODE[method], w, name, flags))
            # 同じ経路の別の method (表に無い method) は、先頭の口に渡す: 口の経路の照合が 405 を返す (実行系の経路の表が、口に届く前に text で断らない)
            rows.append((ANY, w, lst[0][1], flags))
    if groups:
        # どの経路にも合わない要求は、先頭の口に渡す: 口の経路の照合が 404 を返す (契約の形の JSON の誤り。口が返す物と同じ)
        first = next(e for e in entries if e[0] is not None)
        rows.append((ANY, b"/", first[1], PREFIX))
    # 並び: 全く同じ経路・経路の型・終わりの「どれにも合わない」の順。同じ組の中は、method を名指しする行が先 (どの method でも受ける行は後)。
    # 重なる経路の型は、1 対 1 の表が断っているので、どの要求も、合う経路は高々 1 つ (経路どうしの並びに、意味は無い)
    rows.sort(key=lambda r: (2 if r[3] & PREFIX else (1 if r[3] & 4 else 0), r[1], 1 if r[0] == ANY else 0, r[0]))
    return rows


def make_bundle(blobs, rows, allow_bytes):
    """blobs = {名前: (口の id, binary)}・rows = route_rows の戻り・allow_bytes = 許可の表の行 (8 byte × n。終わりの 0 は付けない)。
    戻り = (束の bytes, dict(routes_off=0, allow_off, blob_off={名前: 位置}))。"""
    names = sorted(blobs)
    n = len(rows)
    out = bytearray(32 * (n + 1))
    path_off = []
    for r in rows:
        path_off.append(len(out))
        out += r[1]
    while len(out) % 8:
        out.append(0)
    blob_off = {}
    for nm in names:
        blob_off[nm] = len(out)
        out += blobs[nm][1]
        while len(out) % 8:
            out.append(0)
    tab = bytearray()
    for k, (meth, pre, nm, flags) in enumerate(rows):
        mid, raw = blobs[nm]
        tab += struct.pack("<IIIIIII4x", meth, len(pre), path_off[k], len(raw), blob_off[nm], mid, flags)
    tab += bytes(32)
    out[0:len(tab)] = tab
    allow_off = len(out)
    out += allow_bytes + bytes(8)
    return bytes(out), dict(allow_off=allow_off, blob_off=blob_off, nroutes=n)


def parse_bundle(b):
    """束を読み戻す (試験と、書き換えの作成に使う)。戻り = (経路の行 [(meth, plen, poff, blen, boff, mid, flags)], 許可の表の行 [(mid, no, nargs)] )。"""
    rows, i = [], 0
    while True:
        t = struct.unpack_from("<IIIIIII", b, i)
        if t[1] == 0 and t[3] == 0 and t[0] == 0:
            break
        rows.append(t)
        i += 32
    return rows
