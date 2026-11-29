# -*- coding: utf-8 -*-
"""whole.py -- 契約が、全体の図 (組織図・関係図・相関図・依存関係図) の決まり 4 つに合うかを確かめる。
図の形は whole_form.json で確かめる (形が違う図は、図が無いのと同じ)。

check_dir(figure_dir, contracts) -> (status, lines)
  status: "ok" (全部合う) / "ng" (1 つでも反する) / "unreadable" (図が無い・形が違う = 判定できない)
  lines: 1 行ずつ "OK <id>" か "NG <id> <条件> <説明>"。
R1 組織図 (塊に入る)・R2 関係図 (表の持ち主)・R3 相関図 (外の相手の一覧)・R4 依存関係図 (仕事の鎖・輪・上限)。"""
from __future__ import annotations

import json
from pathlib import Path

from bled.figures import wf_form, wf_rules

HERE = Path(__file__).resolve().parent
FIG_NAMES = ("org", "relation", "correlation", "dependency")


def _register_fixes():
    """Give every rule a `[fix: ...]` in the English output: messages.py keeps its own text where it has one, the rest comes from wf_rules.FIX."""
    try:
        from bled import messages as M
        for k, v in wf_rules.FIX.items():
            M.FIXR.setdefault(k, v)
    except (ImportError, AttributeError):
        pass


_register_fixes()


def canonical(raw):
    """図 1 つの byte を、並びの正規形の byte に: 要素は (型, id) の順・鍵は順・区切りは決まった形。図は集まりなので、要素の並びだけが違う図は、同じ byte に成る。
    読めない byte は、そのまま返す (形の検査が断る)。束を作る道具は、この byte を store に写す (封の記録は、この byte の上に取られる)。"""
    try:
        d = json.loads(raw.decode("utf-8"))
        els = d.get("elements")
        if isinstance(els, list) and all(isinstance(e, dict) and isinstance(e.get("type"), str) and isinstance(e.get("id"), str) for e in els):
            d["elements"] = sorted(els, key=lambda e: (e["type"], e["id"]))
        else:
            return raw
        return (json.dumps(d, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    except (ValueError, AttributeError, TypeError, RecursionError):
        return raw


def not_enforced(figure_dir, files=None):
    """図の中の、強制されない宣言 (読む人の為。まだ、どの検査も強制しない欄) の名前の一覧。図が読めなければ []。"""
    figs, _err = load_figures(figure_dir, files)
    if figs is None:
        return []
    return wf_form.declared_not_enforced(wf_form.load_form(HERE / "whole_form.json"), figs)


def load_figures(figure_dir, files=None):
    """戻り = (図の dict, None) か (None, 理由)。files = {"<名前>.json": bytes} を渡すと、dir を読まずに、その byte から読む (封の道具が、置き場を 1 回だけ読んだ物を渡す)。"""
    d = Path(figure_dir)
    figs = {}
    for k in FIG_NAMES:
        p = d / ("%s.json" % k)
        if (files.get("%s.json" % k) is None) if files is not None else (not p.is_file()):
            return None, "figure missing: %s" % p
        try:
            figs[k] = json.loads(files["%s.json" % k].decode("utf-8") if files is not None else p.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError) as exc:
            return None, "figure unreadable: %s (%s)" % (p, type(exc).__name__)
    form = wf_form.load_form(HERE / "whole_form.json")
    try:
        errs = wf_form.check_figures(form, figs)
        if not errs:
            wf_rules.FigIndex(figs)                          # 形の検査が通った図は、読める。読めなければ、形が違う事にする
    except (AttributeError, TypeError, KeyError, IndexError, ValueError) as exc:
        errs = [("E00", "the figure has a shape the checker cannot read (%s)" % type(exc).__name__)]
    if errs:
        return None, "figure shape is wrong (%d): %s %s" % (len(errs), errs[0][0], errs[0][1])
    return figs, None


def load_world(figure_dir, files=None):
    """世界の契約 (図の dir の world.json)。戻り = (世界の契約か None, 理由か None)。無ければ (None, None)。"""
    from bled.figures import pair
    try:
        if files is not None:
            raw = files.get("world.json")
        else:
            p = Path(figure_dir) / "world.json"
            raw = p.read_bytes() if p.is_file() else None
        if raw is None:
            return None, None
        w = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        return None, "the world contract cannot be read (%s)" % type(exc).__name__
    errs = pair.world_errors(w)
    return (None, errs[0]) if errs else (w, None)


def pair_lines(figs, contracts, world):
    """契約 (操作 + 世界) から出し直した図と、置かれた図の食い違いを、断りの行に。"""
    from bled.figures import pair
    out = []
    for fn, el, field, x, y, src in pair.diff(contracts, world, figs):
        out.append("NG %s:%s D1_pair %s: the contracts say %s (%s); the figure says %s" % (fn, el, field, json.dumps(x, ensure_ascii=False, sort_keys=True), src, json.dumps(y, ensure_ascii=False, sort_keys=True)))
    for op, key, have, every in pair.roles_diff(contracts):
        out.append("NG org:op %s D2_roles exprs.%s.roles: the operation has no role gate, so every role may enter, but this write expression allows %s; "
                   "every role the operation contracts name is %s [fix: give the write expression all of those roles, or add a role gate to the operation and enforce it]"
                   % (op, key, json.dumps(have, ensure_ascii=False), json.dumps(every, ensure_ascii=False)))
    return out


def check_figs(figs, contracts, skip=frozenset(), universe=None, world=None):
    """図は読み込み済み。契約の list を当てる。戻り = (status, lines)。
    universe = 集まりの検査 (図が言う物を、契約が全部使う) に当てる契約の全部 (既定 = contracts)。"""
    try:
        st, lines = _check_figs(figs, contracts, skip, universe)
        if world is not None and "D1_pair" not in skip:           # 契約と図は 2 個 1: 出し直した図と、置かれた図が、丁度同じ事
            pl = pair_lines(figs, [c for c in (universe if universe is not None else contracts) if not wf_rules.contract_shape_error(c)], world)
            if pl:
                st, lines = "ng", lines + pl
        return st, lines
    except (TypeError, KeyError, AttributeError, IndexError, ValueError) as exc:      # 図の決まりの検査が読めない値 (形の検査を抜けた物) は、例外でなく、断りの行にする
        return "ng", ["NG figures R0_figure_unreadable the rules cannot read a value of the figures (%s): run `bled figures check` and fix the element it names" % type(exc).__name__]


def _check_figs(figs, contracts, skip=frozenset(), universe=None):
    ix = wf_rules.FigIndex(figs)
    lines, bad = [], 0
    good = []
    for c in contracts:
        why = wf_rules.contract_shape_error(c)
        if why:
            bad += 1
            lines.append("NG %s R0_contract_shape %s" % (c.get("id") if isinstance(c, dict) else "?", why))
        else:
            good.append(c)
    contracts = good
    if universe is not None:
        universe = [c for c in universe if not wf_rules.contract_shape_error(c)]
    jobs = {c.get("id"): c for c in (universe if universe is not None else contracts) if c.get("id")}
    for c in contracts:
        viol = wf_rules.check_contract(ix, c, jobs, skip=skip)
        if viol:
            bad += 1
            lines += ["NG %s %s %s" % (c.get("id"), cnd, msg) for cnd, msg in viol]
        else:
            lines.append("OK %s" % c.get("id"))
    for subject, cnd, msg in wf_rules.check_set(ix, universe if universe is not None else contracts, skip=skip):
        bad += 1
        lines.append("NG %s %s %s" % (subject, cnd, msg))
    return ("ng" if bad else "ok"), lines


def project_contracts(project, validate):
    """Load the same complete, validated operation set for figures emit and check."""
    contracts = []
    ids, routes = set(), set()
    for path in sorted(project.glob("*.contract.json")):
        try:
            c = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        errors = validate(c)
        if errors:
            return [], ["NG %s %s %s: %s" % (path.name, *e) for e in errors]
        tr = c.get("trigger", {})
        route = (tr.get("method"), tr.get("path"))
        if c["id"] in ids or (all(route) and route in routes):
            return [], ["NG %s: duplicate operation id or route" % path.name]
        ids.add(c["id"])
        routes.add(route)
        contracts.append(c)
    if not contracts:
        raise ValueError("no *.contract.json in %s" % project)
    return contracts, []


def check_dir(figure_dir, contracts, universe=None, files=None):
    figs, err = load_figures(figure_dir, files)
    if figs is None:
        return "unreadable", ["ERROR " + err]
    world, werr = load_world(figure_dir, files)
    if werr:
        return "unreadable", ["ERROR " + werr]
    if world is None:                                         # 文章の側 = 操作の契約 + 世界の契約。世界の契約が無ければ、図と比べる相手が無い: 通さない
        return "unreadable", ["ERROR the world contract is missing: put world.json next to the four figures (it holds what the figures say about the whole system: blocks, tables, parties, limits)"]
    return check_figs(figs, contracts, universe=universe, world=world)
