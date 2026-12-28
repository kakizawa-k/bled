# -*- coding: utf-8 -*-
"""Runs the tickets example through every stage of the package, without changing the package.
Usage: python examples/tickets/run_checks.py <scratch dir (new or empty)>   (run from the directory that holds bled/)
Prints one PASS / FAIL line per item and a total. Exit code 1 if any FAIL. Opens no port, starts no database."""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", BLED_LANG="en")
res = []


def bled(*args):
    p = subprocess.run([PY, "-X", "utf8", "-B", "-m", "bled"] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120)
    return p.returncode, (p.stdout + p.stderr).strip()


def rec(name, ok, info=""):
    res.append(ok)
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, info if not ok or info else ""))


def main():
    if len(sys.argv) != 2:
        print("Usage: python examples/tickets/run_checks.py <scratch dir>", file=sys.stderr)
        return 2
    W = sys.argv[1]
    os.makedirs(W, exist_ok=True)
    if os.listdir(W):
        print("Use a new or empty scratch directory.", file=sys.stderr)
        return 2
    stems = sorted(os.path.basename(f)[:-len(".contract.json")] for f in glob.glob(os.path.join(HERE, "op_*.contract.json")))
    print("operations:", len(stems))
    ex = os.path.join(W, "w")
    os.mkdir(ex)
    for s in stems:
        c, f = os.path.join(HERE, s + ".contract.json"), os.path.join(HERE, s + ".flow.json")
        rc, out = bled("contract", "check", c)
        rec("contract " + s, rc == 0, out[-200:])
        rc, out = bled("flow", "check", c, f)
        rec("flow " + s, rc == 0, out[-200:])
        rc, out = bled("emit", c, f, "--out", ex)
        rec("emit " + s, rc == 0, out[-200:])
        if rc == 0:
            rc, out = bled("conform", c, f, os.path.join(ex, s + ".mouth.blex"), "--names", os.path.join(ex, "lib.names.json"),
                           "--exprno", os.path.join(ex, s + ".exprno.json"))
            rec("conform " + s, rc == 0, out[-300:])
    cs = [os.path.join(HERE, s + ".contract.json") for s in stems]
    rc, out = bled("figures", "check", "--figures", os.path.join(HERE, "figures"), *cs)
    rec("figures check (all operations)", rc == 0 and out.count("OK ") == len(stems), out[-300:])
    for p in glob.glob(os.path.join(HERE, "op_*.contract.json")) + glob.glob(os.path.join(HERE, "op_*.flow.json")):
        shutil.copy(p, ex)
    lib = os.path.join(W, "lib.blex")
    rc, out = bled("lib", "build", "--out", lib)
    rec("lib build", rc == 0, out[-200:])
    store = os.path.join(W, "store")
    rc, out = bled("chain", "build", ex, "--out", store, "--figures", os.path.join(HERE, "figures"), "--lib", lib)
    rec("chain build (%d admitted expected)" % len(stems), rc == 0 and ("admitted %d, rejected 0" % len(stems)) in out and "whole figures ok" in out, out[-300:])
    with tempfile.TemporaryDirectory(prefix="bled-demo-keys-") as keys:
        rc, out = bled("seal", "keygen", "--out", keys)
        rec("seal keygen", rc == 0, out[-200:])
        rc, out = bled("seal", "sign", store, "--key", os.path.join(keys, "seal.priv"))
        rec("seal sign", rc == 0 and "sealed" in out, out[-300:])
        rc, out = bled("seal", "verify", store, "--pub", os.path.join(keys, "seal.pub"))
        rec("seal verify", rc == 0, out[-200:])
    rc, out = bled("scan", HERE)
    rec("scan (words that must not be published)", rc == 0 and "0 hit" in out, out[-300:])
    print("TOTAL pass %d fail %d" % (sum(res), len(res) - sum(res)))
    return 0 if all(res) else 1


if __name__ == "__main__":
    sys.exit(main())
