# -*- coding: utf-8 -*-
"""reemit.py -- 「流れを書き換えても、元の binary が通る」を、作りで閉じる段 (出し直しの一致)。

  check(contract, figure, raw, exprno, common)      今の契約と流れから、出し手 (emit) で出し直した binary が、raw と 1 byte も違わない。
                                                    戻り = (真偽, 文)。違う時は、長さと、最初に違う番地を文に入れる。

口の binary は、元 (契約・流れ・式の番号) の指紋 (emit.src_digest) を持つ。元の、注記でない葉を 1 つでも変えると、指紋が変わり、出し直した binary が変わる。
知らない欄 (key) を足した契約 / 流れは、形の検査 (schema) が拒む。この 2 つで、「読まれない葉」は残らない (tests の test_close_* が、葉ごとの総当たりで確かめる)。
注記の欄 (NOTE_KEYS) は、人が読む説明の文だけ。指紋に入れない。
"""
from __future__ import annotations

from bled.emit.emit import NOTE_KEYS as _EMIT_NOTE_KEYS
from bled.i18n import t

NOTE_KEYS = ("note", "why")       # 注記の欄 (流れの段・契約の式などの「note」・todo の段の「why」)。人が読む説明の文だけ。出し手 (emit.NOTE_KEYS) と同じ物
assert tuple(_EMIT_NOTE_KEYS) == NOTE_KEYS, "注記の欄の宣言が、出し手と違う"


def first_diff(a, b):
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    return n if len(a) != len(b) else -1


def check(contract, figure, raw, exprno, common=None, lib=None):
    """出し直しの一致。戻り = (真偽, 文)。出し手が例外 = 通さない。"""
    from bled.emit import emit as E
    try:
        got, _names = E.emit(contract, figure, exprno, common, lib)
    except Exception as exc:  # noqa: BLE001  (出し直せない = 通さない)
        why = str(exc)[:160]                           # 出し手の断りの文 (EmitError) は、出し手が、今の言葉で出す
        return False, t("cannot re-emit from the current contract and flow: %s: %s [fix: make the contract and flow pass `bled emit`, then bundle the binary it writes]",
                        "今の契約と流れから、出し直せない: %s: %s [直し方: 契約と流れが `bled emit` を通る様にし、それが書いた binary を束に入れる]") % (type(exc).__name__, why)
    if got == raw:
        return True, ""
    return False, t("the binary differs from the one re-emitted from the current contract and flow (bundle %d bytes, re-emitted %d bytes, first differing offset %d) [fix: run `bled emit` again on the current contract and flow, and bundle that binary]",
                    "出し直した binary と違う (束の binary %d byte・出し直し %d byte・最初に違う番地 %d) [直し方: 今の契約と流れに `bled emit` をもう 1 度流し、その binary を束に入れる]") % (len(raw), len(got), first_diff(raw, got))
