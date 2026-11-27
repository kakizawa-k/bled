"""Claim: every gate registered in the chain's gate table has at least one fault that only that gate stops, and switching
off any single gate makes the self-check red (the gate's count drops to 0). No gate is dead weight and none is unchecked.

What it does: lists `bled.chain.chain.GATES`, runs the self-check's stage-only items (`bled.selftest.stage_only`) once with
all gates on, then once per gate with that gate closed (`chain.CLOSE_FAULT`), and counts gates whose own fault went
unnoticed.

  python repro/gate_knockout.py [--tree DIR]
Expected: tried=<number of gates> admitted=0 (21 gates on the reference run; every knocked-out gate turns the check red).
--quick and --seed are accepted for a uniform interface; the run is deterministic and takes seconds.
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402


def main():
    a = _common.parser(__doc__.splitlines()[0]).parse_args()
    _common.load_bled(a.tree)
    from bled import selftest
    from bled.chain import chain as C

    t0 = time.time()
    ctx = C.Ctx()
    items = selftest._items()
    base = selftest.stage_only(items, ctx)
    no_fault = sorted(g for g in C.GATES if base.get(g, 0) < 1)
    print("registered gates: %d / with a fault only they stop: %d / without: %s" % (len(C.GATES), len(C.GATES) - len(no_fault), no_fault))
    missed = []
    for g in C.GATES:
        C.CLOSE_FAULT.add(g)
        try:
            v = selftest.stage_only(items, ctx).get(g)
        except Exception as exc:  # noqa: BLE001
            v = "exception %s" % type(exc).__name__
        finally:
            C.CLOSE_FAULT.clear()
        if v != 0:
            missed.append((g, v))
    print("gates knocked out one at a time: red %d / %d, unnoticed %s" % (len(C.GATES) - len(missed), len(C.GATES), missed))
    ok = not missed and not no_fault and len(C.GATES) > 0
    return _common.result("gate_knockout", len(C.GATES), len(missed) + len(no_fault), "0", ok, t0)


if __name__ == "__main__":
    sys.exit(main())
