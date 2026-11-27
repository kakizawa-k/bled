"""Shared helpers for the reproduction scripts in this directory.

Every script:
  * takes --tree <dir> (default: the root of the repository this script lives in) and imports `bled` from there,
  * prints the location of the imported package (`bled.__file__`) as its FIRST output line,
  * takes --seed N and --quick,
  * ends with one machine-readable line:  RESULT name=... tried=... admitted=... expected=... ok=true|false
  * exits 0 only when the result matches the expectation.
Only the Python standard library and `bled` are used. No network, no listening ports.
"""
from __future__ import annotations

import argparse
import os
import sys
import time

sys.dont_write_bytecode = True
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def parser(desc: str, seed: int = 1) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--tree", default=REPO_ROOT, help="repository root that contains the `bled` package (default: this repository)")
    p.add_argument("--seed", type=int, default=seed, help="random seed (default %(default)s)")
    p.add_argument("--quick", action="store_true", help="a small sample that finishes in minutes instead of the full run")
    return p


def load_bled(tree: str):
    tree = os.path.abspath(tree)
    if not os.path.isdir(os.path.join(tree, "bled")):
        sys.exit("no `bled` package under %s" % tree)
    sys.path.insert(0, tree)
    import bled  # noqa: PLC0415

    print("bled package: %s" % os.path.abspath(bled.__file__), flush=True)
    if not os.path.abspath(bled.__file__).startswith(tree):
        sys.exit("imported `bled` is not the one under --tree (%s); refusing to report numbers" % tree)
    return bled


def result(name: str, tried: int, admitted: int, expected: str, ok: bool, t0: float, **extra) -> int:
    more = "".join(" %s=%s" % (k, v) for k, v in extra.items())
    print("RESULT name=%s tried=%d admitted=%d expected=%s ok=%s sec=%.1f%s" % (name, tried, admitted, expected, "true" if ok else "false", time.time() - t0, more), flush=True)
    return 0 if ok else 1


def quiet(verbose: bool = False):
    """Hide what the chain prints about refused items (its `NG ...` lines) unless --verbose."""
    import contextlib
    import io

    return contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())


def load_ops(d: str, E, id_key: bool = True):
    """Load every op_*.contract.json / .flow.json / .exprno.json triple of an example directory and emit its binary."""
    import glob
    import json

    out = []
    for cp in sorted(glob.glob(os.path.join(d, "op_*.contract.json"))):
        st = cp[: -len(".contract.json")]
        c, f, no = (json.load(open(p, encoding="utf-8")) for p in (cp, st + ".flow.json", st + ".exprno.json"))
        raw, names = E.emit(c, f, no)
        out.append(dict(op=c["id"] if id_key else os.path.basename(st), contract=c, figure=f, raw=raw, names=names, exprno=no))
    return out
