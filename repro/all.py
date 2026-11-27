"""Run every reproduction script in this directory, one after another, and print a table.

  python repro/all.py [--tree DIR] [--seed 1] [--quick]
Ends with a table (claim, tried, admitted, expected, ok, seconds) and one machine-readable line:
  RESULT name=all scripts=N ok_scripts=M ok=true|false sec=...
Exit code 1 when any script printed ok=false, printed no RESULT line, or exited non-zero.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = ["mutation_closure.py", "duplicate_and_prefix.py", "role_enforcement.py", "gate_knockout.py", "store_tamper.py", "decompile_roundtrip.py", "wasm_entry_ops.py"]


def main():
    a = _common.parser(__doc__.splitlines()[0]).parse_args()
    t_all = time.time()
    rows, n_scripts, n_ok = [], 0, 0
    for s in SCRIPTS:
        cmd = [sys.executable, "-X", "utf8", "-B", os.path.join(HERE, s), "--tree", a.tree, "--seed", str(a.seed)] + (["--quick"] if a.quick else [])
        t0 = time.time()
        pr = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = pr.stdout.splitlines()
        print(out[0] if out else "(no output from %s)" % s)
        results = [x for x in out if x.startswith("RESULT ")]
        n_scripts += 1
        script_ok = pr.returncode == 0 and bool(results) and all("ok=true" in x for x in results)
        n_ok += script_ok
        if not results:
            rows.append((s, "-", "-", "-", "FAIL", "%.0f" % (time.time() - t0)))
            print(pr.stderr[-800:])
        for res in results:
            print(res, flush=True)
            kv = dict(re.findall(r"(\w+)=(\S+)", res))
            rows.append((kv.get("name", s), kv.get("tried", "-"), kv.get("admitted", "-"), kv.get("expected", "-"),
                         "ok" if kv.get("ok") == "true" and pr.returncode == 0 else "FAIL", kv.get("sec", "-")))
    print("\n%-22s %8s %9s %22s %5s %7s" % ("claim", "tried", "admitted", "expected", "ok", "sec"))
    for r in rows:
        print("%-22s %8s %9s %22s %5s %7s" % r)
    ok = n_ok == n_scripts
    print("RESULT name=all scripts=%d ok_scripts=%d ok=%s sec=%.1f quick=%s" % (n_scripts, n_ok, "true" if ok else "false", time.time() - t_all, str(a.quick).lower()))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
