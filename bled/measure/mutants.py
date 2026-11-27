"""mutants.py -- check that a check is able to fail.

Put one fault at a time into a file (by a table of text replacements), run the check on each faulty version, and count:

  caught      the check noticed (it failed / the detector said so)
  equivalent  not noticed, and the change does not change behaviour (declared with a reason, or equal on every probe)
  survived    not noticed, not shown equivalent  -> a hole in the check: show a concrete input that exposes it, add a check
  invalid     the faulty text does not even parse (not counted either way)

Use it on the thing under test (faults in the binary / SQL / tool) AND on the check itself (a fault in the checker must
make a meta-check fail: "the checker still flags a known-bad subject").

`detect(path) -> bool` gets the path of ONE faulty copy of the file and returns True when the check noticed.
`probe(path)` (optional) returns anything comparable: the behaviour of the file on inputs wider than the check's own.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import dataclass, field

from .memcap import run_capped

# Reusable replacement tables (text level; the file must still be a source file for the check to read).
PY_COMMON = [
    ("lt_to_le", " < ", " <= "), ("le_to_lt", " <= ", " < "), ("gt_to_ge", " > ", " >= "), ("ge_to_gt", " >= ", " > "),
    ("eq_to_ne", " == ", " != "), ("ne_to_eq", " != ", " == "), ("and_to_or", " and ", " or "), ("or_to_and", " or ", " and "),
    ("plus_to_minus", " + ", " - "), ("plus1_to_plus2", " += 1", " += 2"), ("not_dropped", "not ", ""), ("true_to_false", "True", "False"),
    ("false_to_true", "False", "True"), ("in_to_notin", " in ", " not in "), ("zero_to_one", " 0", " 1"),
]


@dataclass
class Result:
    id: str
    rule: str
    line: int
    status: str
    why: str = ""


@dataclass
class Report:
    source: str
    baseline_ok: bool
    results: list = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for r in self.results if r.status == status)

    @property
    def survivors(self) -> list:
        return [r for r in self.results if r.status == "survived"]

    def lines(self) -> list[str]:
        out = []
        if not self.baseline_ok:
            return [f"FAIL mutants.baseline the check already flags the unmodified file {self.source}: nothing below means anything"]
        for r in self.results:
            if r.status == "survived":
                out.append(f"FAIL mutant {r.id} line {r.line} survived (hole in the check, or an equivalent change that is not yet explained)")
            elif r.status == "equivalent":
                out.append(f"INFO mutant {r.id} line {r.line} equivalent: {r.why}")
        out.append(f"INFO mutants.total {len(self.results)} caught={self.count('caught')} equivalent={self.count('equivalent')} "
                   f"survived={self.count('survived')} invalid={self.count('invalid')}")
        return out


def variants(source: str, rules, max_per_rule: int | None = None):
    """Yield (id, rule_name, line_no, faulty_text): every single occurrence of every rule, one at a time."""
    for name, old, new in rules:
        if not old or old == new:
            continue
        pos, k = 0, 0
        while True:
            i = source.find(old, pos)
            if i < 0 or (max_per_rule is not None and k >= max_per_rule):
                break
            yield f"{name}#{k}", name, source.count("\n", 0, i) + 1, source[:i] + new + source[i + len(old):]
            pos, k = i + len(old), k + 1


def run(source_path: str, rules, detect, workdir: str, equivalents: dict | None = None, probe=None,
        max_per_rule: int | None = None, python_syntax: bool | None = None) -> Report:
    """Run the fault table against `detect`. `equivalents` = {mutant id: reason} declared by a human after reading the change."""
    equivalents = equivalents or {}
    with open(source_path, encoding="utf-8") as f:
        source = f.read()
    base = os.path.basename(source_path)
    if python_syntax is None:
        python_syntax = base.endswith(".py")
    os.makedirs(workdir, exist_ok=True)
    rep = Report(source_path, baseline_ok=not detect(source_path))
    if not rep.baseline_ok:
        return rep
    base_probe = probe(source_path) if probe else None
    for n, (mid, rule, line, text) in enumerate(variants(source, rules, max_per_rule)):
        if python_syntax:
            try:
                compile(text, base, "exec")
            except SyntaxError:
                rep.results.append(Result(mid, rule, line, "invalid", "does not parse"))
                continue
        d = os.path.join(workdir, f"m{n:04d}")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, base)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            noticed = bool(detect(p))
        except Exception as e:  # a detector that crashes noticed nothing sensible: count it as noticed but say so
            rep.results.append(Result(mid, rule, line, "caught", f"detector raised {type(e).__name__}"))
            shutil.rmtree(d, ignore_errors=True)
            continue
        if noticed:
            rep.results.append(Result(mid, rule, line, "caught"))
        elif mid in equivalents:
            rep.results.append(Result(mid, rule, line, "equivalent", f"declared: {equivalents[mid]}"))
        elif probe is not None and _same_probe(probe, p, base_probe):
            rep.results.append(Result(mid, rule, line, "equivalent", "same behaviour on every probe input (a probe is only as wide as you made it)"))
        else:
            rep.results.append(Result(mid, rule, line, "survived"))
        shutil.rmtree(d, ignore_errors=True)
    return rep


def _same_probe(probe, path, base_probe) -> bool:
    try:
        return probe(path) == base_probe
    except Exception:
        return False


def command_detector(cmd_template: list[str], mem_gb: float = 1.0, timeout_s: float = 120.0, cwd: str | None = None):
    """detect() for a command line: every '{file}' in the template is replaced by the faulty file's path.
    The check noticed when the command exits non-zero or runs out of time. The child runs under a memory cap."""
    def detect(path: str) -> bool:
        cmd = [c.replace("{file}", path) for c in cmd_template]
        r = run_capped(cmd, mem_gb, timeout_s, cwd=cwd)
        return r.timed_out or r.returncode != 0
    return detect


def main(argv: list[str]) -> int:
    """python -m bled.measure mutants --source FILE --rules RULES.json --cmd "python check.py --subject {file}" [--work DIR] [--only-python-common]"""
    import argparse
    import shlex
    import tempfile
    p = argparse.ArgumentParser(prog="bled.measure mutants", description=__doc__.split("\n\n")[0])
    p.add_argument("--source", required=True, help="the file to put faults into")
    p.add_argument("--rules", help="JSON: {\"rules\": [[name, old, new], ...], \"equivalents\": {id: reason}}; default = a common table for Python source")
    p.add_argument("--cmd", required=True, help="the check, as one command line; {file} is replaced by the faulty copy. Non-zero exit = noticed")
    p.add_argument("--work", default="", help="work dir (default: a temp dir)")
    p.add_argument("--mem-gb", type=float, default=1.0)
    p.add_argument("--timeout", type=float, default=120.0)
    a = p.parse_args(argv)
    rules, eqs = PY_COMMON, {}
    if a.rules:
        with open(a.rules, encoding="utf-8") as f:
            d = json.load(f)
        rules, eqs = d["rules"], d.get("equivalents", {})
    work = a.work or tempfile.mkdtemp(prefix="bled_mutants_")
    rep = run(a.source, rules, command_detector(shlex.split(a.cmd), a.mem_gb, a.timeout), work, equivalents=eqs)
    for ln in rep.lines():
        print(ln)
    return 1 if (not rep.baseline_ok or rep.survivors) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
