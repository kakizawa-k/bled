"""Measurement (not a pass/fail claim): rewrite every leaf of the sample contracts and flows one at a time, emit the binary AGAIN from the
rewritten sources (what a developer does), and run the chain and the whole-figure check that sealing runs. mutation_closure.py pairs each
rewrite with the ORIGINAL binary, so it measures tampering; this one measures whether two places that say the same thing can disagree and
still be sealed.

A rewrite that passes is not by itself a hole: a value written in one place only (a limit, a text, an input range, a condition of the flow)
may be changed. The output groups the rewrites that pass by the shape of their path, and marks the ones whose old value also appears
elsewhere in the same contract (two places that may have to agree). Use it to look for contradictions, then decide each shape by hand.

  python repro/consistent_rewrites.py [--tree DIR] [--workers 3] [--quick]
Reference run (2026-11-29, before the 8 kinds of contradiction were refused): 35,360 tried, 3,268 passed.
After: 35,429 tried, 2,499 passed; for the 8 kinds only reorderings, widenings and unread labels remain.
"""
from __future__ import annotations

import collections
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402

TREE = None


def _items(tree):
    from bled.emit import emit as E
    out = []
    ex = os.path.join(tree, "examples")
    for d, pre in (("notes", ""), ("tickets", ""), (os.path.join("tickets", "finding_body_range"), "fbr_")):
        for it in _common.load_ops(os.path.join(ex, d), E, id_key=False):
            it["op"] = pre + it["op"]
            out.append(it)
    return out


def _leaves(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _leaves(v, path + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _leaves(v, path + (i,))
    else:
        yield path, x


def _get(doc, path):
    for p in path:
        doc = doc[p]
    return doc


def _example(op):
    return "notes" if op.startswith("op_0000000a") else "tickets"


def _shard(args):
    tree, i, k, limit = args
    _common.load_bled(tree)
    from bled.chain import chain as C
    from bled.conform import mutate_src as MS
    from bled.emit import emit as E
    from bled.figures import whole
    ctx = C.Ctx()
    items = _items(tree)
    base = {}
    for x in items:
        if not x["op"].startswith("fbr_"):
            base.setdefault(_example(x["op"]), []).append(x)
    res = dict(n=0, emit_refused=0, chain_refused=0, whole_refused=0, passed=[])
    idx = 0
    for it in items:
        vals = collections.defaultdict(set)
        for p, v in _leaves(it["contract"]):
            if isinstance(v, str) and v:
                vals[v].add(p)
        muts = [m for m in MS.enumerate_all(it["contract"], it["figure"]) if not MS.is_note(m)]
        if limit:
            muts = muts[:: max(1, len(muts) // limit)][:limit]
        for mut in muts:
            idx += 1
            if idx % k != i:
                continue
            which = mut[0]
            try:
                d = MS.apply(it["contract"] if which == "contract" else it["figure"], mut)
            except (KeyError, IndexError, TypeError):
                continue
            if d is None:
                continue
            c2 = d if which == "contract" else it["contract"]
            f2 = d if which == "flow" else it["figure"]
            res["n"] += 1
            try:
                raw, names = E.emit(c2, f2, it["exprno"])
            except Exception:                                  # noqa: BLE001 - the emitter refusing is a refusal
                res["emit_refused"] += 1
                continue
            if not C.admit(dict(it, contract=c2, figure=f2, raw=raw, names=names), ctx)["ok"]:
                res["chain_refused"] += 1
                continue
            ex = _example(it["op"])
            allc = [c2 if x["contract"]["id"] == it["contract"]["id"] else x["contract"] for x in base[ex]]
            if whole.check_dir(os.path.join(tree, "examples", ex, "figures"), allc)[0] != "ok":
                res["whole_refused"] += 1
                continue
            path = tuple(mut[2])
            try:
                old = _get(it["contract"] if which == "contract" else it["figure"], path)
            except (KeyError, IndexError, TypeError):
                old = None
            dup = sorted("/".join(map(str, q)) for q in vals.get(old, ()) if q != path) if which == "contract" and isinstance(old, str) else []
            res["passed"].append(dict(op=it["op"], which=which, kind=mut[1], path="/".join(map(str, path)),
                                      shape="/".join("*" if isinstance(x, int) else str(x) for x in path), dup=bool(dup)))
    return res


def main():
    p = _common.parser(__doc__.splitlines()[0])
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--json", default=None, help="write every rewrite that passed to this file")
    a = p.parse_args()
    _common.load_bled(a.tree)
    t0 = time.time()
    limit = 50 if a.quick else None
    with mp.Pool(a.workers) as pool:
        parts = pool.map(_shard, [(a.tree, i, a.workers, limit) for i in range(a.workers)])
    tot = {k: sum(p_[k] for p_ in parts) for k in ("n", "emit_refused", "chain_refused", "whole_refused")}
    passed = [x for p_ in parts for x in p_["passed"]]
    if a.json:
        json.dump(passed, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    shapes = collections.Counter((x["which"], x["shape"]) for x in passed)
    dups = collections.Counter((x["which"], x["shape"]) for x in passed if x["dup"])
    print("rewrites tried %d: refused by the emitter %d, by the chain %d, by the whole-figure check %d; passed %d (%d with the old value also elsewhere)"
          % (tot["n"], tot["emit_refused"], tot["chain_refused"], tot["whole_refused"], len(passed), sum(1 for x in passed if x["dup"])))
    for (w, s), n in shapes.most_common(40):
        print("%6d %-8s %s%s" % (n, w, s, "   [old value also in another field: %d]" % dups[(w, s)] if dups[(w, s)] else ""))
    return _common.result("consistent_rewrites", tot["n"], len(passed), "measurement", True, t0, quick=str(a.quick).lower())


if __name__ == "__main__":
    sys.exit(main())
