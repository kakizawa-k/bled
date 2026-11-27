"""compare.py -- declared run against verified run.

  python -m bled.measure compare declared.json verified.json

Both files come from `run_checks.py --json FILE`. Prints one line per line whose verdict differs, lines only one run has,
and the count of PASS / FAIL in each. Exit code 1 when anything differs. The differences are the most useful output of a round:
list each one with a reason in the report.
"""
from __future__ import annotations

import json
import sys

SKIP = ("run",)  # bookkeeping lines (seed, mode) differ by design


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    by = {}
    for r in d["records"]:
        if r["name"].split(".")[0] in SKIP:
            continue
        by.setdefault(r["name"], r)
    return {"seed": d.get("seed"), "counts": d.get("counts", {}), "by": by}


def compare(declared: str, verified: str) -> list[str]:
    a, b = _load(declared), _load(verified)
    out = []
    for n in sorted(set(a["by"]) | set(b["by"])):
        ra, rb = a["by"].get(n), b["by"].get(n)
        if ra is None:
            out.append(f"DIFF {n} only in the verified run: {rb['level']} {rb['msg']}"[:200])
        elif rb is None:
            out.append(f"DIFF {n} only in the declared run: {ra['level']} {ra['msg']}"[:200])
        elif ra["level"] != rb["level"]:
            out.append(f"DIFF {n} declared={ra['level']} verified={rb['level']} :: declared '{ra['msg']}' / verified '{rb['msg']}'"[:300])
    ca, cb = a["counts"], b["counts"]
    out.append(f"INFO compare declared(seed={a['seed']}) PASS={ca.get('PASS')} FAIL={ca.get('FAIL')}  verified(seed={b['seed']}) PASS={cb.get('PASS')} FAIL={cb.get('FAIL')}")
    if a["seed"] == b["seed"]:
        out.append("FINDING compare.same_seed the two runs used the same seed: the second is not a verification")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: compare declared.json verified.json", file=sys.stderr)
        return 2
    lines = compare(argv[0], argv[1])
    print("\n".join(lines))
    return 1 if any(ln.startswith(("DIFF", "FINDING")) for ln in lines) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
