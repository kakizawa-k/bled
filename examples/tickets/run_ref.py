# -*- coding: utf-8 -*-
"""EX2: runs every operation of the tickets example in the reference runtime, with fake database returns, and compares with the contract:
the success path (and the no-op success), and at least two refusals per operation. Also checks which expressions were called
(a refused request must not reach a write; a no-op success must not write; a success must write the audit row).
Usage: python examples/tickets/run_ref.py <scratch dir>   (the scratch dir of run_checks.py: it holds w/ and lib.blex)
Opens no port, starts no database. Exit code 1 if any case differs."""
import glob
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bled import runref
from bled.data.ticket_cases import CASES

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if len(sys.argv) != 2:
        print("Usage: python examples/tickets/run_ref.py <scratch dir of run_checks.py>", file=sys.stderr)
        return 2
    work = Path(sys.argv[1])
    lib = (work / "lib.blex").read_bytes()
    stems = sorted(os.path.basename(f)[:-len(".contract.json")] for f in glob.glob(os.path.join(HERE, "op_*.contract.json")))
    items = []
    for s in stems:
        mouth = (work / "w" / (s + ".mouth.blex")).read_bytes()
        exprno = json.loads((work / "w" / (s + ".exprno.json")).read_text(encoding="utf-8"))
        items.append((mouth, exprno))
    bad = 0
    per = {}
    for name, k, req, db, want, needle, must, mustnot in CASES:
        mouth, exprno = items[k - 1]
        r = runref.run_mouth(mouth, lib, req, db, exprno)
        body = r["body"].decode("utf-8", "replace")
        called = {c[0] if isinstance(c, (list, tuple)) else c for c in r.get("calls", [])}
        no = {v: key for key, v in exprno.items()}
        names = {no.get(c, c) for c in called}
        why = []
        if r["verify"][0] or r["stop"]:
            why.append("verify=%s stop=%s" % (r["verify"], r["stop"]))
        if r["status"] != want:
            why.append("status %s != %s" % (r["status"], want))
        if needle not in body:
            why.append("body lacks %r: %s" % (needle, body[:100]))
        for m in must:
            if m not in names:
                why.append("expression %s was not called" % m)
        for m in mustnot:
            if m in names:
                why.append("expression %s was called but must not be" % m)
        print("%s %s" % ("FAIL" if why else "PASS", name), "; ".join(why))
        bad += bool(why)
        per.setdefault(k, [0, 0])
        per[k][0 if want < 300 else 1] += 1
    print("operations covered:", len(per), "; per operation (success, refusal):", {k: tuple(v) for k, v in sorted(per.items())})
    thin = [k for k in range(1, len(items) + 1) if k not in per or per[k][0] < 1 or per[k][1] < 2]
    print("%s every operation has 1+ success and 2+ refusals (thin: %s)" % ("PASS" if not thin else "FAIL", thin))
    print("TOTAL cases %d, differ %d" % (len(CASES), bad + len(thin)))
    return 1 if bad or thin else 0


if __name__ == "__main__":
    sys.exit(main())
