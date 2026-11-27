"""Claim: the decompiler's Python view of a flow reads back to the same flow, behaves like the flow's binary, and edits
made in the Python text either come back as a flow that still behaves like its own binary, or are refused.

What it does (uses the helpers of tests/test_decompile.py in the same tree):
  1. round trip: flow -> Python text -> flow for the 20 sample flows (must be identical);
  2. behaviour: inputs made from each contract (3 seeds x 24), run through the Python view and through the emitted
     binary on the reference executor; count mismatches;
  3. edits: for each sample, seeded edits of the Python text (good kinds: const, cond, step, bound; bad kinds:
     bad_expr, bad_code, bad_branch). Good edits that are accepted are compared again with their own binary; bad edits
     must be refused;
  4. reformatting: the Python text passed once through `ast.parse` -> `ast.unparse`, with and without carried keys,
     must read back to the same flow.

  python repro/decompile_roundtrip.py [--tree DIR] [--seed 1] [--quick]
Expected (full): round trip 20/20 identical, 897 inputs compared with 0 mismatches (on the reference run), 0 edit
mismatches, all bad edits refused, reformatting identical for every flow. --quick: 1 seed.
  5. machine-made text edits (repro/_decompile_fuzz.py): 2,400 cases (--quick 300); each must be refused or read back
     as exactly the expected flow (a key moving to another step or two names merged is a violation). Expected 0.
     The reference run also drew from extra synthetic shapes not in this repository, so the per-scenario counts differ.
"""
from __future__ import annotations

import ast
import copy
import glob
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402


def main():
    p = _common.parser(__doc__.splitlines()[0])
    p.add_argument("--edits", type=int, default=2400, help="machine-made text edits in part 5 (default 2400; --quick 300)")
    a = p.parse_args()
    _common.load_bled(a.tree)
    from bled.decompile import from_python as FP
    from bled.decompile import to_python as TP
    from tests import test_decompile as T

    print("tests helper: %s" % os.path.abspath(T.__file__))
    t0 = time.time()
    seeds = [a.seed] if a.quick else [a.seed, a.seed + 1, a.seed + 2]
    ops = T.load_ops()
    rt_bad = [o["stem"] for o in ops if T.round_trip(o["flow"])]
    print("1. round trip: flows %d, with a difference %d %s" % (len(ops), len(rt_bad), rt_bad[:5]))

    def view(flow):
        src, meta, _st = TP.to_python(flow, verify=False)
        meta["order"] = list(flow)
        return src, meta

    n_in = n_cmp = n_bad = n_uns = 0
    for seed in seeds:
        for op in ops:
            src, meta = view(op["flow"])
            raw, _ = T.build(op)
            inputs = T.make_inputs(op, seed)
            n, bad, uns, _ok2, _ref = T.compare(op, src, raw, inputs)
            n_in += len(inputs)
            n_cmp += n
            n_bad += len(bad)
            n_uns += len(uns)
    print("2. behaviour: inputs %d, compared %d, mismatches %d, unsupported %d" % (n_in, n_cmp, n_bad, n_uns))

    ed_n = ed_ok = ed_cmp = ed_bad = bad_n = bad_refused = 0
    for seed in seeds:
        for op in ops:
            src, meta = view(op["flow"])
            for kind in T.EDIT_KINDS + T.BAD_KINDS:
                ed = T.edit(kind, src, random.Random("%s/%s/%s" % (seed, kind, op["stem"])))
                if ed is None:
                    continue
                ed_n += 1
                ok, _why, _flow2, raw2 = T.bring_back(op, ed, meta)
                if kind in T.BAD_KINDS:
                    bad_n += 1
                    bad_refused += not ok
                    continue
                if not ok:
                    continue
                ed_ok += 1
                n, bad, _u, _a, _b = T.compare(op, ed, raw2, T.make_inputs(op, 100 + seed)[:10])
                ed_cmp += n
                ed_bad += len(bad)
    print("3. edits: made %d, good edits accepted %d, inputs compared %d, mismatches %d, bad edits refused %d / %d"
          % (ed_n, ed_ok, ed_cmp, ed_bad, bad_refused, bad_n))

    base = [(o["stem"], o["flow"]) for o in ops]
    for cp in sorted(glob.glob(os.path.join(a.tree, "examples", "tickets", "finding_body_range", "op_*.flow.json"))):
        base.append((os.path.basename(cp), json.load(open(cp, encoding="utf-8"))))
    rnd = random.Random(a.seed)

    def steps_all(steps):
        for s in steps:
            yield s
            for k in ("then", "else", "do"):
                if isinstance(s.get(k), list):
                    yield from steps_all(s[k])

    n_re = same = 0
    for _name, f in base:
        for variant in range(4):
            g = copy.deepcopy(f)
            if variant:
                for s in steps_all(g["main"]["steps"]):
                    if s["op"] in ("set", "in", "body", "if", "for", "do", "setitem", "return") and rnd.random() < 0.5:
                        s["marker"] = "k%d" % rnd.randrange(10 ** 6)
            src, meta, _ = TP.to_python(g)
            try:
                back = FP.from_python(ast.unparse(ast.parse(src)) + "\n", meta)
                ok = json.dumps(back, sort_keys=True) == json.dumps(g, sort_keys=True)
            except FP.Unreadable:
                ok = False
            n_re += 1
            same += ok
    print("4. reformatting (ast.unparse once): flows %d, identical %d" % (n_re, same))
    import _decompile_fuzz

    n_fz, v_fz = _decompile_fuzz.run(TP, FP, T, [copy.deepcopy(f) for _n, f in base], a.seed, 300 if a.quick else a.edits)
    print("5. machine-made text edits: cases %d, violations %d" % (n_fz, v_fz))
    fails = len(rt_bad) + n_bad + ed_bad + (bad_n - bad_refused) + (n_re - same) + v_fz
    ok = fails == 0 and n_cmp > 0 and ed_ok > 0 and n_fz > 0
    return _common.result("decompile_roundtrip", len(ops) + n_cmp + ed_n + n_re + n_fz, fails, "0", ok, t0,
                          inputs=n_in, mismatches=n_bad, edits=ed_n, bad_refused=bad_refused, reformat_same=same,
                          text_edits=n_fz, text_violations=v_fz, quick=str(a.quick).lower())


if __name__ == "__main__":
    sys.exit(main())
