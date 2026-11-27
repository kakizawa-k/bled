"""Claim: every single-leaf rewrite of a sample contract or flow, submitted together with the ORIGINAL binary, is refused
by the chain (0 admitted), and with the re-emit stage switched off, some of them do get through (the stage is load-bearing).

What it does: for each of the 23 sample operations (examples/notes, examples/tickets, examples/tickets/finding_body_range)
it enumerates every leaf rewrite that `bled.conform.mutate_src.enumerate_all` produces, pairs the rewritten contract/flow
with the binary emitted from the unmodified sources, and runs the chain (`bled.chain.chain`).
Counts: admitted by the whole chain; admitted by contract+flow+reemit+conform alone; admitted when 'reemit' is ignored.
Rewrites that come back identical to the original and annotation-only rewrites are not counted.

  python repro/mutation_closure.py [--tree DIR] [--workers 2] [--quick]
Expected (full): tried=35007 admitted=0, and >0 admitted without re-emit (2371 on the reference run).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402

FOUR = ("contract", "flow", "reemit", "conform")


def items(tree, E):
    ex = os.path.join(tree, "examples")
    out = []
    for d, pre in (("notes", ""), ("tickets", ""), (os.path.join("tickets", "finding_body_range"), "fbr_")):
        for it in _common.load_ops(os.path.join(ex, d), E, id_key=False):
            it["op"] = pre + it["op"]
            out.append(it)
    return out


def shard(tree, i, k, limit):
    from bled.chain import chain as C
    from bled.conform import mutate_src as MS
    from bled.emit import emit as E

    ctx = C.Ctx()
    r = dict(n=0, skipped=0, notes=0, chain=0, four=0, no_reemit=0, base_ok=0, ops=0, admitted=[])
    idx = 0
    for it in items(tree, E):
        r["ops"] += 1
        if i == 0:
            r["base_ok"] += 1 if C.admit(it, ctx)["ok"] else 0
        muts = MS.enumerate_all(it["contract"], it["figure"])
        if limit:
            muts = muts[:: max(1, len(muts) // limit)][:limit]
        for mut in muts:
            idx += 1
            if idx % k != i:
                continue
            st = MS.run_one(it, mut, ctx)
            if st is None:
                r["skipped"] += 1
                continue
            if MS.is_note(mut):
                r["notes"] += 1
                continue
            r["n"] += 1
            if MS.passes(st):
                r["chain"] += 1
                r["admitted"].append([it["op"], mut[0], mut[1], "/".join(str(x) for x in mut[2])])
            if all(st.get(s) == "ok" for s in FOUR):
                r["four"] += 1
            if MS.passes(st, ("reemit",)):
                r["no_reemit"] += 1
    return r


def main():
    p = _common.parser(__doc__.splitlines()[0])
    p.add_argument("--workers", type=int, default=2, help="child processes (default 2)")
    p.add_argument("--shard", default=None, help=argparse_hidden())
    a = p.parse_args()
    _common.load_bled(a.tree)
    limit = 50 if a.quick else None
    if a.shard:
        i, k, out = a.shard.split(":", 2)
        json.dump(shard(a.tree, int(i), int(k), limit), open(out, "w", encoding="utf-8"))
        return 0
    t0 = time.time()
    td = tempfile.mkdtemp(prefix="bled_repro_mut_")
    procs = []
    for i in range(a.workers):
        o = os.path.join(td, "s%d.json" % i)
        cmd = [sys.executable, "-X", "utf8", "-B", os.path.abspath(__file__), "--tree", a.tree, "--shard", "%d:%d:%s" % (i, a.workers, o)] + (["--quick"] if a.quick else [])
        procs.append((o, subprocess.Popen(cmd, stdout=subprocess.DEVNULL)))
    tot = dict(n=0, skipped=0, notes=0, chain=0, four=0, no_reemit=0, base_ok=0, ops=0, admitted=[])
    bad = 0
    for o, pr in procs:
        pr.wait()
        if pr.returncode != 0 or not os.path.exists(o):
            bad += 1
            continue
        d = json.load(open(o, encoding="utf-8"))
        for key in ("n", "skipped", "notes", "chain", "four", "no_reemit", "base_ok"):
            tot[key] += d[key]
        tot["ops"] = d["ops"]
        tot["admitted"] += d["admitted"]
    print("operations %d (originals admitted %d) / rewrites counted %d (%s) / identical-to-original %d / annotation-only %d / failed shards %d"
          % (tot["ops"], tot["base_ok"], tot["n"], "sample of 50 per operation" if a.quick else "all", tot["skipped"], tot["notes"], bad))
    print("admitted by the whole chain: %d   by contract+flow+reemit+conform: %d   with re-emit ignored: %d" % (tot["chain"], tot["four"], tot["no_reemit"]))
    for x in tot["admitted"][:10]:
        print("  admitted:", x)
    ok = bad == 0 and tot["n"] > 0 and tot["chain"] == 0 and tot["four"] == 0 and tot["no_reemit"] > 0 and tot["base_ok"] == tot["ops"]
    return _common.result("mutation_closure", tot["n"], tot["chain"], "0_and_no_reemit_gt_0", ok, t0, no_reemit=tot["no_reemit"], quick=str(a.quick).lower())


def argparse_hidden():
    import argparse

    return argparse.SUPPRESS


if __name__ == "__main__":
    sys.exit(main())
