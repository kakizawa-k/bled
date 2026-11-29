# -*- coding: utf-8 -*-
"""図の形の検査 (WF1)。汎用の部分: 製品の語を持たない。形の定義 (form/whole_form.json) を読んで当てる。

使い方:  check_figures(form, figs) -> [(code, message)]   (空なら、形は正しい)
  figs = {"org": {...}, "relation": {...}, "correlation": {...}, "dependency": {...}}
"""
from __future__ import annotations

import functools
import json

TYPES_SIMPLE = {
    "bool": lambda v: isinstance(v, bool),
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "text": lambda v: isinstance(v, str),
    "obj": lambda v: isinstance(v, dict),
    "list": lambda v: isinstance(v, list),
    "any": lambda v: True,
}


@functools.lru_cache(maxsize=8)
def _load_form_cached(path_str: str):
    with open(path_str, encoding="utf-8") as fh:
        return json.load(fh)


def load_form(path):
    return _load_form_cached(str(path))


FIELD_CLASSES = ("a", "b", "c", "d")          # a = 契約と突き合わせる / b = 図の中の決まりが読む / d = 強制されない宣言 (読む人の為。まだ、どの検査も強制しない)


def field_table(form):
    """欄の表: 形の定義の、全部の欄を [(図, 要素の型, 欄, 分け, 読む決まり)] で。形の定義から列挙する (手の一覧でない)。分けの無い欄は、分け None。"""
    return [(fn, tn, f, fd.get("class"), fd.get("read_by", "")) for fn, fdef in sorted(form["figures"].items()) for tn, tdef in sorted(fdef["elements"].items())
            for f, fd in sorted((tdef.get("fields") or {}).items())]


def field_table_errors(form, rules_source):
    """欄の表が、形の定義と、決まりの source と合っているか。戻り = [理由]。
    (1) 全部の欄が、分け (a・b・d) を持つ (2) 決まりの source が読む名前の欄には、a か b が 1 つは在る (3) source が読まない名前の欄は、全部 d (読まれていない欄を、強制していると言わない)。"""
    errs = []
    by_name = {}
    for fn, tn, f, cls, _rb in field_table(form):
        if cls not in FIELD_CLASSES:
            errs.append("欄 %s.%s.%s に、分け (class) が無い" % (fn, tn, f))
        by_name.setdefault(f, []).append(cls)
    for f, classes in sorted(by_name.items()):
        read = ('["%s"]' % f) in rules_source or ('"%s")' % f) in rules_source
        if read and not any(c in ("a", "b") for c in classes):
            errs.append("欄 %s は、決まりの source が読むのに、表は、強制されない宣言 (d) だけ" % f)
        if not read and any(c in ("a", "b") for c in classes):
            errs.append("欄 %s は、決まりの source が読まないのに、表は、読むと言う (a か b)" % f)
    for k in form.get("reader_keys", []):
        if k in by_name:
            errs.append("読む人の為の鍵 %s が、欄の名前と重なる" % k)
    return errs


def declared_not_enforced(form, figs):
    """図の中に、実際に書かれている、強制されない宣言 (分け d・空でない値) の名前 ["図.型.id.欄"]。封の道具と CLI が、数と名前を出す。"""
    out = []
    for fn, fdef in sorted(form["figures"].items()):
        for el in (figs.get(fn) or {}).get("elements", []):
            tdef = fdef["elements"].get(el.get("type")) or {}
            for f, fd in sorted((tdef.get("fields") or {}).items()):
                v = (el.get("fields") or {}).get(f)
                if fd.get("class") == "d" and isinstance(v, dict) and v.get("src") != "empty":
                    out.append("%s.%s.%s.%s" % (fn, el.get("type"), el.get("id"), f))
    return sorted(out)


def canon_id(keys):
    """要素の id は、keys から、この 1 つの関数で決まる (id を、keys と別に書き換えられない)。決まりの無い keys の組は None。"""
    ks = set(keys)
    if ks == {"name"}:
        return keys["name"]
    if ks == {"from", "to"}:
        return "%s->%s" % (keys["from"], keys["to"])
    if ks == {"method", "path"}:
        return "%s %s" % (keys["method"], keys["path"])
    return None


def _walk_keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from _walk_keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk_keys(v)


def check_figures(form, figs):
    errs = []

    def E(code, msg):
        errs.append((code, msg))

    children = set()
    for el in (figs.get("org") or {}).get("elements", []):
        if el.get("type") == "block":
            pf = (el.get("fields") or {}).get("parent")
            if isinstance(pf, dict) and pf.get("src") != "empty" and isinstance(pf.get("v"), str):
                children.add(pf["v"])
    srcs = set(form["src_values"])
    whys = set(form["why_values"])
    forbidden = set(form["forbidden_keys"])
    ids = {}          # "fig.type" -> set(id)
    screen_keys = set()
    els = {}          # "fig.type" -> {id: element}
    for fname, fdef in form["figures"].items():
        fig = figs.get(fname)
        if fig is None:
            E("E01", f"図が無い: {fname}")
            continue
        if fig.get("form") != form["form"] or fig.get("figure") != fname:
            E("E01", f"form / figure の印が違う: {fname}")
        for t in fdef["elements"]:
            ids.setdefault(f"{fname}.{t}", set())
            els.setdefault(f"{fname}.{t}", {})
        for el in fig.get("elements", []):
            t = el.get("type")
            tkey = f"{fname}.{t}"
            if t not in fdef["elements"]:
                E("E02", f"未知の要素の型: {tkey}")
                continue
            tdef = fdef["elements"][t]
            eid = el.get("id")
            if not isinstance(eid, str) or not eid:
                E("E03", f"id が無い: {tkey}")
                continue
            if eid in ids[tkey]:
                E("E04", f"id の重なり: {tkey} {eid}")
            ids[tkey].add(eid)
            els[tkey][eid] = el
    # 要素ごと
    for fname, fdef in form["figures"].items():
        fig = figs.get(fname)
        if fig is None:
            continue
        for el in fig.get("elements", []):
            t = el.get("type")
            if t not in fdef["elements"]:
                continue
            tdef = fdef["elements"][t]
            tkey = f"{fname}.{t}"
            eid = el.get("id")
            keys = el.get("keys")
            if not isinstance(keys, dict) or set(keys) != set(tdef["keys"]):
                E("E03", f"keys の欄が違う: {tkey} {eid}")
            elif not all(isinstance(v_, str) and v_ for v_ in keys.values()):
                E("E23", f"keys の値が、空でない文字列でない: {tkey} {eid}")
            elif canon_id(keys) is not None and eid != canon_id(keys):
                E("E22", f"id が keys と合わない: {tkey} {eid} (keys から決まる id は {canon_id(keys)})")
            elif tkey == "correlation.screen":
                screen = (keys["route"], keys["root"])
                if screen in screen_keys:
                    E("E04", f"画面の keys が重なる: {tkey} {eid}")
                screen_keys.add(screen)
            for k in _walk_keys(el):
                if k in forbidden:
                    E("E16", f"持ってはいけない鍵 ({k}): {tkey} {eid}")
                    break
            if tdef.get("exists_in"):
                if eid not in ids.get(tdef["exists_in"], set()):
                    E("E15", f"{tdef['exists_in']} に無い: {tkey} {eid}")
            for kn, tgt in (tdef.get("key_refs") or {}).items():
                v = (keys or {}).get(kn)
                if v not in ids.get(tgt, set()):
                    E("E19", f"keys の参照切れ: {tkey} {eid} {kn}={v}")
            flds = el.get("fields")
            if not isinstance(flds, dict):
                E("E05", f"fields が無い: {tkey} {eid}")
                continue
            for fn in tdef["fields"]:
                if fn not in flds:
                    E("E05", f"欄の欠け: {tkey} {eid} {fn}")
            for fn, fv in flds.items():
                if fn not in tdef["fields"]:
                    E("E06", f"未知の欄: {tkey} {eid} {fn}")
                    continue
                spec = tdef["fields"][fn]
                if not isinstance(fv, dict) or "src" not in fv or "v" not in fv:
                    E("E07", f"欄が {{v, src}} でない: {tkey} {eid} {fn}")
                    continue
                s = fv["src"]
                if s not in srcs:
                    E("E08", f"出どころの値が違う: {tkey} {eid} {fn} {s}")
                    continue
                if s in ("declared", "inferred") and not fv.get("rule"):
                    E("E09", f"規則名が無い: {tkey} {eid} {fn}")
                if s == "inferred" and fv.get("cand") is not True:
                    E("E09", f"候補の印が無い: {tkey} {eid} {fn}")
                if s == "declared" and fv.get("cand"):
                    E("E09", f"宣言に候補の印: {tkey} {eid} {fn}")
                if s == "stamped" and not fv.get("by"):
                    E("E20", f"判を押した人の記録が無い: {tkey} {eid} {fn}")
                if s == "empty":
                    if fv["v"] is not None or fv.get("why") not in whys:
                        E("E10", f"空の欄の形が違う: {tkey} {eid} {fn}")
                    continue
                v = fv["v"]
                t2 = spec["t"]
                if t2 == "ref":
                    if v is None and spec.get("nullable"):
                        continue
                    if not isinstance(v, str):
                        E("E11", f"型が違う (ref): {tkey} {eid} {fn}")
                        continue
                    if v not in ids.get(spec["to"], set()):
                        E("E12", f"参照切れ: {tkey} {eid} {fn} -> {v}")
                    elif spec.get("leaf") and v in children:
                        E("E14", f"葉でない塊に入っている: {tkey} {eid} {fn} -> {v}")
                elif t2 == "refs":
                    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                        E("E11", f"型が違う (refs): {tkey} {eid} {fn}")
                        continue
                    if v != sorted(set(v)):
                        E("E17", f"集合が整っていない (重複か順序): {tkey} {eid} {fn}")
                    if len(v) < spec.get("min", 0):
                        E("E17", f"集合が小さい: {tkey} {eid} {fn}")
                    for x in v:
                        if x not in ids.get(spec["to"], set()):
                            E("E12", f"参照切れ: {tkey} {eid} {fn} -> {x}")
                else:
                    if not TYPES_SIMPLE[t2](v):
                        E("E11", f"型が違う ({t2}): {tkey} {eid} {fn}")
            if tdef.get("fixed_id") and eid != tdef["fixed_id"]:
                E("E21", f"id が決まっている ({tdef['fixed_id']}): {tkey} {eid}")
    for fname, fdef in form["figures"].items():           # 1 個でなければならない要素は、0 個も複数個も誤り (重複エラーなし)
        for t, tdef in fdef["elements"].items():
            if tdef.get("singleton") and figs.get(fname) is not None:
                n_s = len(ids.get(f"{fname}.{t}", ()))
                if n_s != 1:
                    E("E18", f"1 個でなければならない: {fname}.{t} が {n_s} 個")
    # 組織図: 親子に輪が無い
    org = els.get("org.block", {})
    parent = {}
    for bid, el in org.items():
        pf = (el.get("fields") or {}).get("parent")
        parent[bid] = pf.get("v") if isinstance(pf, dict) and pf.get("src") != "empty" else None
    roots = sorted(b for b, p in parent.items() if p is None)
    if org and len(roots) != 1:                           # 木の形: 根 (親の無い塊) は 1 つ。親を消した塊が、2 つ目の根に成る図は、通さない
        E("E24", f"組織図の根 (親の無い塊) が 1 つでない: {roots}")
    for bid in org:
        seen = set()
        cur = bid
        while cur is not None and cur in parent:
            if cur in seen:
                E("E13", f"親子の輪: {bid}")
                break
            seen.add(cur)
            cur = parent[cur]
    return errs
