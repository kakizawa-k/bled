"""lines.py -- the base of a check script.

A check script prints one line per check, each starting with one of
  PASS     the line holds (only printed when the check really ran and held)
  FAIL     a line is broken, or could not be checked (a check that did not run is never a pass)
  FINDING  breaks no line, but a reader deciding whether to rely on the thing should know
  INFO     a number or a note, no verdict
and at the end a summary. The exit code is 1 when there is at least one FAIL.

Options every script gets:  --seed N|fresh   --quick   --only A,B   --json PATH

    from bled.measure.lines import Lines
    L = Lines("what this script checks")

    @L.line("L1", place="parser")            # place = which part is at fault when this fails
    def l1(ctx):
        return ctx.rng.random() < 2          # True / False / (bool, "message") / None (= not implemented)

    @L.line("L2", slow=True)                 # skipped with --quick; a skip is never a pass
    def l2(ctx): ...

    raise SystemExit(L.finish())
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import traceback
from dataclasses import dataclass, field

LEVELS = ("PASS", "FAIL", "FINDING", "INFO")


class NotImplementedLine(Exception):
    """Raise from a line that is not written yet. It is reported as FAIL (never silently skipped)."""


def fresh_seed() -> int:
    """A seed nobody has seen. The party that re-runs the checks uses this, not the builder."""
    return int.from_bytes(os.urandom(4), "big") % 10**8


@dataclass
class Ctx:
    seed: int
    quick: bool
    rng: random.Random
    extra: dict = field(default_factory=dict)


class Lines:
    def __init__(self, description: str = "", argv=None, out=None):
        p = argparse.ArgumentParser(description=description or None)
        p.add_argument("--seed", default="1", help="integer, or 'fresh' for a seed nobody has seen (default 1 = the builder's own seed)")
        p.add_argument("--quick", action="store_true", help="short version (15 minutes at most): lines marked slow are skipped and reported as skipped")
        p.add_argument("--only", default="", help="comma separated line names (prefix match), e.g. L1,S2")
        p.add_argument("--json", default="", help="also write the results to this file")
        self.args, self.rest = p.parse_known_args(argv)
        self.seed = fresh_seed() if self.args.seed == "fresh" else int(self.args.seed)
        self.seed_is_default = self.args.seed == "1"
        self.quick = self.args.quick
        self.only = [s for s in self.args.only.split(",") if s]
        self.out = out or sys.stdout
        self.ctx = Ctx(self.seed, self.quick, random.Random(self.seed))
        self.counts = {k: 0 for k in LEVELS}
        self.skipped = 0
        self.records: list[dict] = []
        self.blocked: str | None = None
        self._t0 = time.time()
        self._lines: list[tuple] = []
        self.emit("INFO", "run", f"seed={self.seed} quick={self.quick} only={','.join(self.only) or '-'}")
        if self.seed_is_default:
            self.emit("INFO", "run.seed", "default seed: this is the builder's own run. The party that accepts re-runs with --seed fresh")

    # ---- output -------------------------------------------------------
    def emit(self, level: str, name: str, msg: str = "", place: str = "") -> None:
        assert level in LEVELS
        self.counts[level] += 1
        self.records.append({"level": level, "name": name, "msg": msg, "place": place})
        print(f"{level} {name} {msg}".rstrip(), file=self.out, flush=True)

    def passed(self, name, msg="", place=""): self.emit("PASS", name, msg, place)
    def fail(self, name, msg="", place=""): self.emit("FAIL", name, msg, place)
    def finding(self, name, msg="", place=""): self.emit("FINDING", name, msg, place)
    def info(self, name, msg="", place=""): self.emit("INFO", name, msg, place)

    def selected(self, name: str) -> bool:
        return not self.only or any(name == o or name.startswith(o) for o in self.only)

    # ---- checks -------------------------------------------------------
    def check(self, name: str, ok, msg: str = "", place: str = "") -> bool:
        """Report one condition directly. After a failed require(), nothing can pass."""
        if not self.selected(name):
            return True
        if self.blocked:
            self.fail(name, f"not checked: precondition failed ({self.blocked})", place)
            return False
        ok = bool(ok)
        (self.passed if ok else self.fail)(name, msg, place)
        return ok

    def require(self, name: str, ok, msg: str = "") -> bool:
        """A precondition, e.g. 'the system under test is running'. When it fails, every later check fails too.
        (A check script once printed a pass after reading stored records while the system was down.)"""
        if bool(ok):
            self.passed(name, msg)
            return True
        self.fail(name, msg)
        self.blocked = name
        return False

    def line(self, name: str, place: str = "", slow: bool = False, text: str = ""):
        """Decorator: register a line. Run by finish(), in registration order."""
        def deco(fn):
            self._lines.append((name, place, slow, text or (fn.__doc__ or "").strip(), fn))
            return fn
        return deco

    def _run(self, name, place, slow, text, fn):
        if not self.selected(name):
            return
        if slow and self.quick:
            self.skipped += 1
            self.info(name, "SKIPPED (--quick): not a pass, not checked", place)
            return
        if self.blocked:
            self.fail(name, f"not checked: precondition failed ({self.blocked})", place)
            return
        try:
            r = fn(self.ctx)
        except NotImplementedLine as e:
            self.fail(name, f"not implemented yet: {e}", place)
            return
        except Exception as e:  # a crashing check is a failed line, and the script goes on
            tb = traceback.extract_tb(e.__traceback__)[-1]
            self.fail(name, f"check crashed: {type(e).__name__}: {e} ({os.path.basename(tb.filename)}:{tb.lineno})", place)
            return
        msg = ""
        if isinstance(r, tuple):
            r, msg = r[0], str(r[1])
        if r is None:
            self.fail(name, "not implemented yet (returned None)" + (f": {msg}" if msg else ""), place)
        else:
            (self.passed if r else self.fail)(name, msg, place)

    def finish(self) -> int:
        for item in self._lines:
            self._run(*item)
        by_place: dict[str, int] = {}
        for r in self.records:
            if r["level"] == "FAIL":
                k = r["place"] or "(none)"
                by_place[k] = by_place.get(k, 0) + 1
        c = self.counts
        print(f"SUMMARY PASS={c['PASS']} FAIL={c['FAIL']} FINDING={c['FINDING']} INFO={c['INFO']} SKIPPED={self.skipped} "
              f"seed={self.seed} mode={'quick' if self.quick else 'full'} seconds={time.time() - self._t0:.1f}", file=self.out, flush=True)
        if by_place:
            print("FAIL-BY-PLACE " + " ".join(f"{k}={v}" for k, v in sorted(by_place.items())), file=self.out, flush=True)
        if self.quick or self.skipped or self.only:
            print("NOTE this run is partial (--quick / --only / skipped lines): it is not an acceptance run", file=self.out, flush=True)
        if self.args.json:
            with open(self.args.json, "w", encoding="utf-8") as f:
                json.dump({"seed": self.seed, "quick": self.quick, "counts": c, "skipped": self.skipped, "records": self.records}, f, ensure_ascii=False, indent=1)
        return 1 if c["FAIL"] else 0
