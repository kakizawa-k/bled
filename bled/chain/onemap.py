# -*- coding: utf-8 -*-
"""onemap.py -- 1 回の組み立ての中の、1 対 1 の対応の表。

  (操作の名前 = 契約の file) ⇄ (契約の id) ⇄ (経路 = method + 経路の型) ⇄ (口の id) ⇄ (束の表の行) ⇄ (束の blob)

が、全部 1 対 1 である事を、1 つの関数で見る。1 対 1 でない所が 1 つでも在れば、どの 2 つかを言って、**両方とも**入れない
(後の方だけ落とす、にしない: 並べ方で勝つ方が変わるので)。束を作る時 (chain.build_store)・封の時 (seal.sign_store)・封の確かめ (seal.verify_store)・
束の表を作る時 (bundle.route_rows) が、同じ関数を通る。経路の正規化 (route_key) も、ここ 1 か所。

  route_key(method, path)       経路の鍵。引数の名前・大文字小文字・末尾の「/」・重なった「/」・% の逃がしの違いは、同じ経路として数える (紛らわしい 2 つを、両方とも断る為)
  clashes(items)                {items の番号: [理由]}。空 = 1 対 1
  bundle_errors(bundle, items)  束から読み戻した表 (行と blob) が、通った口の集まりと同じか。戻り = [理由]。空 = 同じ
"""
from __future__ import annotations

import hashlib
import re
import struct
from urllib.parse import unquote

from bled.i18n import t


def route_key(method, path):
    p = unquote(str(path or ""))
    p = re.sub(r"\{[^}]*\}", "{}", p)
    p = re.sub(r"/{2,}", "/", p).casefold()
    if len(p) > 1:
        p = p.rstrip("/")
    return "%s %s" % (str(method or "").upper(), p or "/")


WILD = 1                          # 束の表の行の中で、「引数 1 区切り」を表す byte (経路の字には出ない値)
F_PREFIX, F_PATTERN = 2, 4        # 束の表の行の flags: 2 = 前方一致 (どの経路にも合わない要求を受ける、終わりの 1 行だけ)・4 = 経路の型 (WILD を含む)


def segments(path):
    """経路の型を、区切りの並びに: '/a/{x}/b' -> ['a', None, 'b'] (None = 引数 1 区切り)。"""
    return [None if re.fullmatch(r"\{[^}]*\}", s) else s for s in str(path or "").split("/")[1:]]


def wire(path):
    """束の表に置く、経路の型の byte 列: 決まった語はそのまま・引数は WILD 1 byte。実行系 (参照・機械語) は、この byte 列を、そのまま照合する (match_wire と同じ規則)。"""
    return b"/" + b"/".join(bytes([WILD]) if s is None else s.encode("utf-8") for s in segments(path))


def match_wire(w, path):
    """経路の型の byte 列 w に、要求の経路 (bytes) が合うか。決まった byte は一致・WILD は「/ を含まない 1 byte 以上」・両方が同時に尽きる。機械語の実行系 (rtnet の rt_pat) と同じ手順。"""
    i = j = 0
    while i < len(w):
        if w[i] == WILD:
            i += 1
            if j >= len(path) or path[j] == 47:
                return False
            while j < len(path) and path[j] != 47:
                j += 1
        else:
            if j >= len(path) or path[j] != w[i]:
                return False
            i += 1
            j += 1
    return j == len(path)


def overlap(p1, p2):
    """2 つの経路の型に、どちらにも合う要求が在るか: 区切りの数が同じで、全部の区切りが「同じ語か、どちらかが引数」。"""
    a, b = segments(p1), segments(p2)
    return len(a) == len(b) and all(x is None or y is None or x == y for x, y in zip(a, b))


def dispatch(bundle, method, path):
    """束の表に、要求 (method・経路) を通す。戻り = 合った行 (meth, plen, poff, blen, boff, mid, flags) か None。表を上から見て、経路が合い、method が合う (か、どの method でも受ける行) 最初の行。
    実行系の振り分け (rtnet の dispatch) と同じ規則。"""
    from bled.chain import bundle as B
    code = B.METHOD_CODE.get(str(method).upper())
    p = path if isinstance(path, bytes) else str(path).encode("utf-8")
    for r in B.parse_bundle(bundle):
        pat = bundle[r[2]:r[2] + r[1]]
        hit = match_wire(pat, p) if r[6] & F_PATTERN else (p.startswith(pat) if r[6] & F_PREFIX else p == pat)
        if hit and r[0] in (B.ANY, code):
            return r
    return None


SAMPLE_ARGS = ("1", "a.b", ".", "..", "x" * 200, "あ", "%2F", "a b", "a?b".split("?")[0])      # 引数に入れる、端の値 (束の読み戻しが、口ごとに、見本の要求を表に通す)


def mouth_id_of(contract_id):
    """口の id = 契約の id の SHA-256 の頭 32 bit (出し手が口の頭に書く物と同じ)。"""
    return struct.unpack("<I", hashlib.sha256(str(contract_id).encode("utf-8")).digest()[:4])[0]


def row(it):
    c = it.get("contract") or {}
    trig = c.get("trigger") or {}
    return dict(op=str(it.get("op")), id=str(c.get("id")), route=route_key(trig.get("method"), trig.get("path")), mid="%08x" % mouth_id_of(c.get("id")))


LABEL = {"op": ("operation name (file)", "操作の名前 (file)"), "id": ("contract id", "契約の id"), "route": ("route (method + path)", "経路 (method + 経路の型)"), "mid": ("mouth id", "口の id")}


def clashes(items):
    """1 対 1 でない所。戻り = {items の番号: [理由 (どの 2 つか)]}。同じ鍵を持つ物は、全部 (両方とも) 載る。"""
    rows = [row(it) for it in items]
    out = {}
    for key in ("op", "id", "route", "mid"):
        groups = {}
        for i, r in enumerate(rows):
            groups.setdefault(r[key], []).append(i)
        for val, idx in groups.items():
            if len(idx) < 2:
                continue
            who = ", ".join("%s (id %s, %s)" % (rows[i]["op"], rows[i]["id"], rows[i]["route"]) for i in idx)
            msg = t("not one-to-one: the same %s %r belongs to %d operations: %s -- none of them is bundled [fix: keep exactly one contract per id and per route; remove or rename the others]",
                    "1 対 1 でない: 同じ %s %r を、操作 %d 個が持つ: %s -- どれも束に入れない [直し方: id ごと・経路ごとに、契約を 1 つだけにする。ほかは消すか、名前を変える]") % (t(*LABEL[key]), val, len(idx), who)
            for i in idx:
                out.setdefault(i, []).append(msg)
    # 「要求 → 口」まで 1 対 1: 同じ method で、どちらにも合う要求が在る 2 つの経路の型 (例: /a/{x} と /a/b) は、両方とも断る (優先の決まりを持たない)
    by = {}
    for i, it in enumerate(items):
        trig = (it.get("contract") or {}).get("trigger") or {}
        norm = rows[i]["route"].split(" ", 1)[1]
        by.setdefault((str(trig.get("method") or "").upper(), len(segments(norm))), []).append((i, norm))
    for (_m, _n), lst in by.items():
        for a in range(len(lst)):
            for b in range(a + 1, len(lst)):
                (i, p1), (j, p2) = lst[a], lst[b]
                if p1 != p2 and overlap(p1.replace("{}", "{x}"), p2.replace("{}", "{x}")):
                    msg = t("not one-to-one: a request can match both routes %s (%s) and %s (%s) -- neither is bundled [fix: change one of the two routes so that no request fits both]",
                            "1 対 1 でない: 経路 %s (%s) と %s (%s) の、どちらにも合う要求が在る -- どちらも束に入れない [直し方: どの要求も、片方にだけ合う様に、経路を変える]") % (rows[i]["route"], rows[i]["op"], rows[j]["route"], rows[j]["op"])
                    out.setdefault(i, []).append(msg)
                    out.setdefault(j, []).append(msg)
    return out


def bundle_errors(bundle, items):
    """束から読み戻した表 (経路の行と blob) が、通った口の集まり (items) と同じか。口 1 つに blob 1 つ・blob の中身は、その口の binary・行は、通った口だけを指す。"""
    from bled.chain import bundle as B
    errs = []
    try:
        rows = B.parse_bundle(bundle)
    except (struct.error, IndexError):
        return [t("the bundle has no valid route table", "束に、正しい経路の表が無い")]
    want = {}
    for it in items:
        raw = it["raw"]
        mid = struct.unpack_from("<I", raw, 8)[0] if len(raw) >= 12 else None
        if mid != mouth_id_of(it["contract"]["id"]):
            errs.append(t("the mouth id in the binary of %s is not the one of its contract id", "%s の binary の口の id が、契約の id の物と違う") % it.get("op"))
        if mid in want:
            errs.append(t("two mouths have the same mouth id %08x", "口 2 つが、同じ口の id %08x を持つ") % mid)
        want[mid] = it
    blobs = {}
    for meth, plen, poff, blen, boff, mid, flags in rows:
        if mid not in want:
            errs.append(t("a route row of the bundle points to mouth %08x, which is not among the admitted mouths", "束の経路の行が、通った口に無い口 %08x を指す") % mid)
            continue
        if bundle[boff:boff + blen] != want[mid]["raw"]:
            errs.append(t("the binary in the bundle for mouth %08x (%s) is not the admitted binary", "束の中の、口 %08x (%s) の binary が、通った binary と違う") % (mid, want[mid].get("op")))
        blobs.setdefault(boff, set()).add(mid)
    for boff, mids in blobs.items():
        if len(mids) > 1:
            errs.append(t("one binary in the bundle stands for %d mouths", "束の binary 1 つが、口 %d 個を兼ねる") % len(mids))
    seen = {m for ms in blobs.values() for m in ms}
    for mid, it in want.items():
        if mid not in seen:
            errs.append(t("the admitted mouth %s (%08x) is not in the bundle", "通った口 %s (%08x) が、束に無い") % (it.get("op"), mid if mid is not None else 0))
            continue
        # 口ごとに、自分の経路の見本の要求 (引数に、端の値) を、束の表に通す: 自分に届く事 (= ほかの口の経路の要求は、ほかの口に届く。並びに依らない)
        trig = it["contract"]["trigger"]
        segs = segments(trig.get("path", ""))
        for val in (SAMPLE_ARGS if None in segs else ("",)):
            req = "/" + "/".join(val if s is None else s for s in segs)
            r = dispatch(bundle, trig.get("method"), req)
            if r is None or r[5] != mid:
                errs.append(t("a request for %s %s (%s) does not reach its own mouth %s: the route table sends it to %s", "%s %s の要求 (%s) が、自分の口 %s に届かない: 束の表は %s に渡す") % (
                    trig.get("method"), trig.get("path"), req[:60], it.get("op"), ("mouth %08x" % r[5]) if r else "no mouth"))
                break
    if len(blobs) != len(want):
        errs.append(t("the bundle holds %d binaries for %d admitted mouths", "束の binary が %d 個・通った口が %d 個") % (len(blobs), len(want)))
    return errs
