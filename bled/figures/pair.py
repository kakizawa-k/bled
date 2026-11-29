# -*- coding: utf-8 -*-
"""pair.py -- 契約 (文章) と全体の図は、2 個 1。文章の側 = 操作ごとの契約の全部 + 世界の契約 1 枚。
ここから、図の 4 種 (組織・関係・相関・依存) の「比べる部分」を、1 つの関数 (generate) で出し直し、置かれた図の同じ部分 (project) と、丁度同じかを比べる (diff)。
違えば、文章の側 (世界の契約のどの節か・操作の契約か) と、図の側の両方を名指す。どちらが正しいかは、機械は決めない。

比べる部分 = 要素の型・id・keys と、欄の値 (v。空の欄は null)。比べない物 = 読む人の為の欄 (形の定義の class c: link_name) と、値の中の読む人の為の鍵 (reader_keys: rule・note)・出どころの札 (src・why)。
1 つの値は 1 か所: 世界の値 (塊の木と所有者・表の持ち主の塊と個人の data の印・外の相手と送ってよい data・上限・時刻で起きる仕事) は、世界の契約にだけ。
操作の契約は、自分が決める事 (入口・自分の塊・触る表・外に送る data の種類・積む仕事) だけ。

世界の契約の形 (form = bled-world/1。file = 図の dir の world.json):
  blocks [{name, parent, owner, purpose}]・tables [{name, owner_block, pii (相関の図に在る表だけ)}]・parties [{name, allowed_data}]・limits [{name, max_chain_len, no_cycle}]
  tasks [{name, calls}]・timers [{name, calls, order, spec}]・jobs [{name, block}]・screens [{route, root, calls}]・op_deps [{method, path, recheck}]・same_groups [{name, members}]"""
from __future__ import annotations

import json

from bled.figures import wf_form, wf_rules

WORLD_FORM = "bled-world/1"
# 世界の契約の節 → 図の (種類, 要素の型)。表 (tables) だけは、関係の図の持ち主の塊と、相関の図の個人の data の印を、1 行にまとめる
SECTIONS = (("blocks", "org", "block"), ("jobs", "org", "job"), ("parties", "correlation", "party"), ("screens", "correlation", "screen"),
            ("limits", "dependency", "limits"), ("tasks", "dependency", "task"), ("timers", "dependency", "timer"), ("op_deps", "dependency", "op_dep"), ("same_groups", "dependency", "same_group"))
WORLD_KEYS = ("form", "tables") + tuple(s for s, _f, _t in SECTIONS)


def _form():
    from bled.figures import whole
    return wf_form.load_form(whole.HERE / "whole_form.json")


def _v(fv):
    """図の欄の値 {src, v, …} から、比べる値。空の欄は None。文字列の一覧は、並びを決める (集まり)。"""
    if not isinstance(fv, dict) or fv.get("src") == "empty":
        return None
    v = fv.get("v")
    return sorted(v) if isinstance(v, list) and all(isinstance(x, str) for x in v) else v


def _fields(form, fn, tn):
    return [f for f, fd in sorted((form["figures"][fn]["elements"][tn].get("fields") or {}).items()) if fd.get("class") != "c"]


def element_key(typ, keys, eid=None):
    # Screens have two keys and may carry a display id chosen by the author.
    if typ == "screen":
        eid = json.dumps(keys, sort_keys=True, ensure_ascii=False)
    elif eid is None:
        eid = wf_form.canon_id(keys) if all(isinstance(v, str) for v in keys.values()) else json.dumps(keys, sort_keys=True)
    return "%s %s" % (typ, eid)


def project(figs, form=None):
    """置かれた図の、比べる部分: {図: {"型 id": {keys, fields}}}。"""
    form = form or _form()
    out = {}
    for fn, fdef in sorted(form["figures"].items()):
        d = {}
        for el in figs[fn]["elements"]:
            if el.get("type") in fdef["elements"]:
                d[element_key(el["type"], el["keys"], el["id"])] = {"keys": el["keys"], "fields": {f: _v((el.get("fields") or {}).get(f)) for f in _fields(form, fn, el["type"])}}
        out[fn] = d
    return out


def world_from_figures(figs, form=None):
    """逆向きの読み: 置かれた図から、世界の契約を作る (図にだけ在った値の、文章の側の置き場)。"""
    form = form or _form()
    w = {"form": WORLD_FORM}
    for sec, fn, tn in SECTIONS:
        rows = [dict(el["keys"], **{f: _v(el["fields"].get(f)) for f in _fields(form, fn, tn)}) for el in figs[fn]["elements"] if el["type"] == tn]
        w[sec] = sorted(rows, key=lambda r: json.dumps(r, sort_keys=True, ensure_ascii=False))
    tabs = {}
    for el in figs["relation"]["elements"]:
        if el["type"] == "table":
            tabs[el["id"]] = {"name": el["id"], "owner_block": _v(el["fields"].get("owner_block"))}
    for el in figs["correlation"]["elements"]:
        if el["type"] == "table":
            tabs.setdefault(el["id"], {"name": el["id"], "owner_block": None})["pii"] = _v(el["fields"].get("pii"))
    w["tables"] = [tabs[k] for k in sorted(tabs)]
    return w


def world_bytes(world):
    return (json.dumps(world, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")


def world_errors(world):
    """世界の契約の形。戻り = [理由]。知らない節・節の型の違いを、名指して断る。"""
    if not isinstance(world, dict) or world.get("form") != WORLD_FORM:
        return ["the world contract is not an object with form %s" % WORLD_FORM]
    errs = ["unknown section %s in the world contract" % k for k in sorted(world) if k not in WORLD_KEYS]
    for k in WORLD_KEYS[1:]:
        if not isinstance(world.get(k), list) or any(not isinstance(r, dict) for r in world.get(k)):
            errs.append("section %s of the world contract is not a list of objects" % k)
    if not errs:                                             # 1 つの値は 1 か所: 同じ名前の行を 2 つ置けない (後の行が勝つ、を作らない)
        form = _form()
        keysof = {sec: form["figures"][fn]["elements"][tn]["keys"] for sec, fn, tn in SECTIONS}
        keysof["tables"] = ["name"]
        for sec, ks in sorted(keysof.items()):
            seen = set()
            for r in world.get(sec, []):
                kk = json.dumps([r.get(k) for k in ks], sort_keys=True, ensure_ascii=False)
                if kk in seen:
                    errs.append("section %s of the world contract has two rows for %s" % (sec, kk))
                seen.add(kk)
        want = {sec: set(form["figures"][fn]["elements"][tn]["keys"]) | set(_fields(form, fn, tn)) for sec, fn, tn in SECTIONS}
        for sec, ks in sorted(want.items()):                 # 行は、決まった欄を丁度持つ (欠け・知らない欄を通さない)
            for r in world.get(sec, []):
                if set(r) != ks:
                    errs.append("a row of section %s of the world contract does not have exactly the fields %s (missing %s, unknown %s)" % (sec, sorted(ks), sorted(ks - set(r)), sorted(set(r) - ks)))
        for r in world.get("tables", []):
            if not ({"name", "owner_block"} <= set(r) <= {"name", "owner_block", "pii"}):
                errs.append("a row of section tables of the world contract does not have the fields name, owner_block and (for a table of the correlation figure) pii: %s" % sorted(r))
    return errs


def generate(contracts, world, form=None):
    """操作の契約の全部 + 世界の契約 → 図の 4 種の、比べる部分 (project と同じ形)。"""
    form = form or _form()
    g = {fn: {} for fn in sorted(form["figures"])}

    def put(fn, tn, keys, fields):
        g[fn][element_key(tn, keys)] = {"keys": keys, "fields": fields}
    for sec, fn, tn in SECTIONS:
        tdef = form["figures"][fn]["elements"][tn]
        for row in world.get(sec, []):
            put(fn, tn, {k: row.get(k) for k in tdef["keys"]}, {f: row.get(f) for f in _fields(form, fn, tn)})
    for c in contracts:
        tr = c.get("trigger") or {}
        if tr.get("method") and tr.get("path"):
            put("org", "op", {"method": tr["method"], "path": tr["path"]}, {"block": c.get("block")})
    owner = {t.get("name"): t.get("owner_block") for t in world.get("tables", [])}
    wr, rd = wf_rules._usage(contracts)
    for t in sorted({t for _b, t in wr | rd}):
        put("relation", "table", {"name": t}, {"owner_block": owner.get(t)})
    links = {}
    for used, flag in ((rd, "read_allowed"), (wr, "write_allowed")):
        for b, t in used:
            o = owner.get(t)
            if o and o != b:
                links.setdefault((b, o), {"read_allowed": False, "write_allowed": False})[flag] = True
    for (b, o), flags in sorted(links.items()):
        put("relation", "link", {"from": b, "to": o}, flags)
    for t in world.get("tables", []):
        if "pii" in t:
            put("correlation", "table", {"name": t.get("name")}, {"pii": t.get("pii")})
    return g


def diff(contracts, world, figs, form=None):
    """文章の側 (操作の契約 + 世界の契約) が言う物と、図が言う物の、食い違い。戻り = [(図, 要素, 欄, 文章の側の値, 図の側の値, 文章の側の置き場)]。空なら、丁度同じ。"""
    form = form or _form()
    a, b = generate(contracts, world, form), project(figs, form)
    where = {(fn, tn): "world contract: %s" % sec for sec, fn, tn in SECTIONS}
    where.update({("org", "op"): "operation contracts: trigger, block", ("relation", "table"): "operation contracts: reads / writes; world contract: tables",
                  ("relation", "link"): "operation contracts: reads / writes; world contract: tables.owner_block", ("correlation", "table"): "world contract: tables.pii"})
    out = []
    for fn in sorted(a):
        for el in sorted(set(a[fn]) | set(b[fn])):
            src = where.get((fn, el.split(" ", 1)[0]), "?")
            x, y = a[fn].get(el), b[fn].get(el)
            if x is None or y is None:
                out.append((fn, el, "(element)", "says it" if x else "(none)", "says it" if y else "(none)", src))
                continue
            if x["keys"] != y["keys"]:
                out.append((fn, el, "keys", x["keys"], y["keys"], src))
            for f in sorted(set(x["fields"]) | set(y["fields"])):
                if x["fields"].get(f) != y["fields"].get(f):
                    out.append((fn, el, f, x["fields"].get(f), y["fields"].get(f), src))
    # 世界の契約の中で、操作の契約と突き合わせる物: 外の相手に送ってよい data = その相手に送る操作の data の和 (丁度同じ)・表は、どれかの操作が触る
    sent = {}
    for c in contracts:
        for g_ in c.get("egress", []):
            sent.setdefault(g_.get("dest"), set()).update(g_.get("data") or [])
    for p in world.get("parties", []):
        if sorted(sent.get(p.get("name"), set())) != sorted(p.get("allowed_data") or []):
            out.append(("correlation", "party %s" % p.get("name"), "allowed_data", sorted(p.get("allowed_data") or []), sorted(sent.get(p.get("name"), set())), "world contract: parties.allowed_data <-> operation contracts: egress[].data (the figure column shows what the operations send)"))
    wr, rd = wf_rules._usage(contracts)
    for t in sorted({t for _b, t in wr | rd}):
        put("relation", "table", {"name": t}, {"owner_block": owner.get(t)})
    links = {}
    for used, flag in ((rd, "read_allowed"), (wr, "write_allowed")):
        for b, t in used:
            o = owner.get(t)
            if o and o != b:
                links.setdefault((b, o), {"read_allowed": False, "write_allowed": False})[flag] = True
    for (b, o), flags in sorted(links.items()):
        put("relation", "link", {"from": b, "to": o}, flags)
    for t in world.get("tables", []):
        if "pii" in t:
            put("correlation", "table", {"name": t.get("name")}, {"pii": t.get("pii")})
    return g


def diff(contracts, world, figs, form=None):
    """文章の側 (操作の契約 + 世界の契約) が言う物と、図が言う物の、食い違い。戻り = [(図, 要素, 欄, 文章の側の値, 図の側の値, 文章の側の置き場)]。空なら、丁度同じ。"""
    form = form or _form()
    a, b = generate(contracts, world, form), project(figs, form)
    where = {(fn, tn): "world contract: %s" % sec for sec, fn, tn in SECTIONS}
    where.update({("org", "op"): "operation contracts: trigger, block", ("relation", "table"): "operation contracts: reads / writes; world contract: tables",
                  ("relation", "link"): "operation contracts: reads / writes; world contract: tables.owner_block", ("correlation", "table"): "world contract: tables.pii"})
    out = []
    for fn in sorted(a):
        for el in sorted(set(a[fn]) | set(b[fn])):
            src = where.get((fn, el.split(" ", 1)[0]), "?")
            x, y = a[fn].get(el), b[fn].get(el)
            if x is None or y is None:
                out.append((fn, el, "(element)", "says it" if x else "(none)", "says it" if y else "(none)", src))
                continue
            if x["keys"] != y["keys"]:
                out.append((fn, el, "keys", x["keys"], y["keys"], src))
            for f in sorted(set(x["fields"]) | set(y["fields"])):
                if x["fields"].get(f) != y["fields"].get(f):
                    out.append((fn, el, f, x["fields"].get(f), y["fields"].get(f), src))
    # 世界の契約の中で、操作の契約と突き合わせる物: 外の相手に送ってよい data = その相手に送る操作の data の和 (丁度同じ)・表は、どれかの操作が触る
    sent = {}
    for c in contracts:
        for g_ in c.get("egress", []):
            sent.setdefault(g_.get("dest"), set()).update(g_.get("data") or [])
    for p in world.get("parties", []):
        if sorted(sent.get(p.get("name"), set())) != sorted(p.get("allowed_data") or []):
            out.append(("correlation", "party %s" % p.get("name"), "allowed_data", sorted(p.get("allowed_data") or []), sorted(sent.get(p.get("name"), set())), "world contract: parties.allowed_data <-> operation contracts: egress[].data (the figure column shows what the operations send)"))
    wr, rd = wf_rules._usage(contracts)
    used = {t for _b, t in wr | rd}
    for t in world.get("tables", []):
        if t.get("name") not in used:
            out.append(("relation", "table %s" % t.get("name"), "(element)", "world contract lists it", "no operation reads or writes it", "world contract: tables"))
    return out


def roles_diff(contracts):
    """役の門の無い操作は、入口で役を絞らない (ログインした誰でも)。その書く式の役 = この世界の役の全部 = 操作の契約の全部が名指す役の和 (丁度同じ)。
    1 つの操作の中の役の門と書く式の役は、契約の検査 (S36) が突き合わせる。ここは操作を跨ぐ所 (1 つの契約だけでは、全部の役が分からない)。
    戻り = [(操作の id, 書く式の key, 書く式の役, 全部の役)]。空なら、食い違い無し。"""
    every = sorted({x for c in contracts for g_ in c.get("gates", []) if g_.get("kind") == "role" for x in g_.get("roles") or []}
                   | {x for c in contracts for e in c.get("exprs", []) if e.get("rw") == "w" for x in e.get("roles") or []})
    out = []
    for c in contracts:
        if any(g_.get("kind") == "role" for g_ in c.get("gates", [])):
            continue
        for e in c.get("exprs", []):
            if e.get("rw") == "w" and sorted(e.get("roles") or []) != every:
                out.append((c.get("id"), e.get("key"), sorted(e.get("roles") or []), every))
    return out


def same(contracts, world, figs, form=None):
    """出し直した図と、置かれた図の、比べる部分が、正規形の byte で丁度同じか。"""
    form = form or _form()
    return json.dumps(generate(contracts, world, form), sort_keys=True, ensure_ascii=False) == json.dumps(project(figs, form), sort_keys=True, ensure_ascii=False)
