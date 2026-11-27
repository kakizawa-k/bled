"""holdout.py -- split a list of cases, by a seed, into three groups.

  seen    : may be looked at while the rules and tools are written
  blind   : not looked at while rules are written; used to see whether the rules carry over (open only after the freeze)
  sealed  : used once, at the very end. open_sealed() records the use and refuses a second one.

Same seed + same items -> same split (it does not depend on the order the items arrive in).
`strata` (a function item -> label) keeps every kind of case in every group in proportion.
"""
from __future__ import annotations

import json
import os
import random
import time
from collections import defaultdict


def split(items, seed: int, fractions=(0.6, 0.2, 0.2), strata=None) -> dict:
    assert abs(sum(fractions) - 1.0) < 1e-9, "fractions must add up to 1"
    groups = {"seen": [], "blind": [], "sealed": []}
    by = defaultdict(list)
    for it in sorted(set(items), key=str):
        by[strata(it) if strata else ""].append(it)
    rnd = random.Random(seed)
    for st in sorted(by, key=str):
        xs = by[st]
        rnd.shuffle(xs)
        n_blind = round(len(xs) * fractions[1])
        n_sealed = round(len(xs) * fractions[2])
        groups["blind"] += xs[:n_blind]
        groups["sealed"] += xs[n_blind:n_blind + n_sealed]
        groups["seen"] += xs[n_blind + n_sealed:]
    return {k: sorted(v, key=str) for k, v in groups.items()}


def write(path: str, items, seed: int, fractions=(0.6, 0.2, 0.2), strata=None, force: bool = False) -> dict:
    """Split and save. Refuses to re-split an existing file (a re-split after looking is how held-out groups get contaminated)."""
    if os.path.exists(path) and not force:
        raise FileExistsError(f"{path} exists: the split is made once. Use force only if nobody has looked at any group yet")
    g = split(items, seed, fractions, strata)
    rec = {"seed": seed, "fractions": list(fractions), "n": {k: len(v) for k, v in g.items()}, "groups": g, "sealed_used": None}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


def load(path: str, group: str) -> list:
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    if group == "sealed":
        raise PermissionError("use open_sealed() for the sealed group")
    return rec["groups"][group]


def open_sealed(path: str, who: str = "", force: bool = False) -> list:
    """Return the sealed group and record the use. A second call raises, unless force=True (then the use is recorded as a repeat)."""
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    if rec.get("sealed_used") and not force:
        raise PermissionError(f"the sealed group was already used ({rec['sealed_used']}); it counts once")
    rec["sealed_used"] = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "by": who, "repeat": bool(rec.get("sealed_used"))}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec["groups"]["sealed"]
