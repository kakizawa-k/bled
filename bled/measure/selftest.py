"""selftest.py -- `python -m bled.measure selftest`

A small sample measurement (a stable merge sort and its check script) used to show that the tools do what they claim:

  a  the correct subject passes the check script (two different seeds)
  b  five or more faults put into the subject, one at a time, are all caught by the check script
  c  a change that does not change behaviour is reported as equivalent, not as a hole
  d  after a freeze, changing / adding / removing a file is reported
  e  the split into seen / blind / sealed groups is the same for the same seed, and the sealed group opens once
  f  a child under a 200 MB cap that tries to take 300 MB is stopped; a child that stays inside the cap is not; a timeout stops the tree
  g  faults put into the check script itself are noticed by a meta-check (it must still flag every known-bad subject)
  h  a skipped line is never a pass; a failed precondition blocks every later pass
  j  compare lists a line whose verdict differs between two runs, and says when both runs used the same seed
  i  stop_own refuses a process whose command line does not carry your marker, and stops one that does

Runs in a temporary directory outside the source tree. Does not use the network. Starts at most one child at a time.
"""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

from . import freeze, holdout, mutants
from .lines import Lines
from .memcap import CapResult, run_capped, stop_own

SUBJECT = '''\
def stable_sort(items, key=None):
    if key is None:
        key = lambda x: x
    n = len(items)
    if n <= 1:
        return list(items)
    mid = n // 2
    left = stable_sort(items[:mid], key)
    right = stable_sort(items[mid:], key)
    out = []
    i = j = 0
    while i < len(left) and j < len(right):
        if key(right[j]) < key(left[i]):
            out.append(right[j])
            j += 1
        else:
            out.append(left[i])
            i += 1
    out.extend(left[i:])
    out.extend(right[j:])
    return out
'''

# faults, one at a time: (name, old text, new text)
SUBJECT_RULES = [
    ("cut_base", "n <= 1", "n < 1"),
    ("mid_ceil", "n // 2", "(n + 1) // 2"),                       # does not change behaviour
    ("mid_plus", "n // 2", "n // 2 + 1"),
    ("unstable", "key(right[j]) < key(left[i])", "key(right[j]) <= key(left[i])"),
    ("descend", "key(right[j]) < key(left[i])", "key(right[j]) > key(left[i])"),
    ("skip", "j += 1", "j += 2"),
    ("or_loop", " and ", " or "),
    ("lose_left", "out.extend(left[i:])", "out.extend(left[i + 1:])"),
    ("lose_right", "out.extend(right[j:])", "out.extend(right[j:j])"),
    ("alias", "return list(items)", "return items"),
    ("wrong_side", "out.append(right[j])", "out.append(left[i])"),
    ("key_none", "if key is None", "if key is not None"),
]
EQUIVALENT_EXPECTED = "mid_ceil#0"

CHECKER = r'''
"""check script for the sample subject: python check_sorter.py --subject FILE [--seed N|fresh] [--quick] [--only S1]"""
import argparse
import importlib.util
from collections import Counter

from bled.measure.lines import Lines

L = Lines("sample sort checks")
ap = argparse.ArgumentParser(add_help=False)
ap.add_argument("--subject", required=True)
args, _ = ap.parse_known_args(L.rest)
spec = importlib.util.spec_from_file_location("subject", args.subject)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
S = mod.stable_sort


def lists(rng, n, size, span):
    return [[rng.randrange(span) for _ in range(rng.randrange(size))] for _ in range(n)]


@L.line("S1", place="order")
def s1(ctx):
    """the output is in order"""
    for xs in lists(ctx.rng, 200, 30, 10) + [[], [1], [2, 1]]:
        r = S(xs)
        if not all(a <= b for a, b in zip(r, r[1:])):
            return False, f"not in order for {xs}"
    return True


@L.line("S2", place="content")
def s2(ctx):
    """nothing lost, nothing added"""
    for xs in lists(ctx.rng, 200, 30, 10):
        if Counter(S(xs)) != Counter(xs):
            return False, f"content changed for {xs}"
    return True


@L.line("S3", place="stability")
def s3(ctx):
    """equal keys keep their input order"""
    for _ in range(200):
        xs = [(ctx.rng.randrange(4), i) for i in range(ctx.rng.randrange(25))]
        r = S(xs, key=lambda p: p[0])
        want = sorted(xs, key=lambda p: p[0])
        if r == want:
            continue
        return False, f"unstable for {xs}"
    return True


@L.line("S4", place="aliasing")
def s4(ctx):
    """the input is not changed and the output is a new list"""
    for xs in lists(ctx.rng, 50, 8, 5) + [[], [7]]:
        before = list(xs)
        r = S(xs)
        if xs != before or r is xs:
            return False, f"input touched or returned as is: {xs}"
    return True


@L.line("S5", place="edges")
def s5(ctx):
    """edge cases"""
    big = [ctx.rng.randrange(50) for _ in range(1000)]
    cases = [[], [1], [3, 3, 3], list(range(20, 0, -1)), big]
    return all(S(c) == sorted(c) for c in cases)


@L.line("S6", place="order", slow=True)
def s6(ctx):
    """a larger random sample (skipped by --quick)"""
    return all(S(xs) == sorted(xs) for xs in lists(ctx.rng, 3000, 300, 1000))


raise SystemExit(L.finish())
'''

# faults for the check script itself (text of CHECKER)
CHECKER_RULES = [
    ("order_flip", "a <= b", "a >= b"),
    ("order_off", "if not all(a <= b for a, b in zip(r, r[1:])):", "if False:"),
    ("stab_off", "if r == want:", "if True:"),
    ("stab_len", "if r == want:", "if len(r) == len(want):"),
    ("content_off", "if Counter(S(xs)) != Counter(xs):", "if False:"),
    ("alias_off", "if xs != before or r is xs:", "if xs != before:"),
    ("edge_off", "return all(S(c) == sorted(c) for c in cases)", "return True"),
    ("fewer", "lists(ctx.rng, 200, 30, 10) + [[], [1], [2, 1]]", "[]"),
    ("narrow", "ctx.rng.randrange(4), i", "0, i"),
]


def _env(pkg_root: str) -> dict:
    e = dict(os.environ)
    e["PYTHONPATH"] = pkg_root + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    return e


def _probe_factory():
    import importlib.util
    import itertools

    def probe(path: str):
        spec = importlib.util.spec_from_file_location("probe_subject", path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        out = []
        for n in range(6):                                   # every list up to length 5 over 3 key values, tags = position
            for ks in itertools.product(range(3), repeat=n):
                xs = [(k, i) for i, k in enumerate(ks)]
                try:
                    r = m.stable_sort(xs, key=lambda p: p[0])
                    out.append((tuple(r), r is xs))
                except Exception as e:                       # noqa: BLE001
                    out.append(type(e).__name__)
        return out
    return probe


def run(argv: list[str]) -> int:
    pkg_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the folder that holds the bled package
    L = Lines("bled.measure selftest", argv=argv)
    tmp = tempfile.mkdtemp(prefix="bled_measure_selftest_")
    try:
        _run(L, tmp, pkg_root)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return L.finish()


def _run(L: Lines, tmp: str, pkg_root: str) -> None:
    env = _env(pkg_root)
    subj = os.path.join(tmp, "subject", "sorter.py")
    chk = os.path.join(tmp, "check_sorter.py")
    os.makedirs(os.path.dirname(subj))
    with open(subj, "w", encoding="utf-8", newline="\n") as f:
        f.write(SUBJECT)
    with open(chk, "w", encoding="utf-8", newline="\n") as f:
        f.write(CHECKER)

    def check_run(subject: str, checker: str = chk, *extra: str, timeout: float = 120) -> CapResult:
        return run_capped([sys.executable, "-B", checker, "--subject", subject, *extra], 1.0, timeout, cwd=tmp, env=env)

    # a ------------------------------------------------------------------
    r1, r2 = check_run(subj, chk, "--seed", "11"), check_run(subj, chk, "--seed", "fresh")
    ok_a = r1.returncode == 0 and r2.returncode == 0 and "PASS S1" in r1.stdout and not re.search(r"^FAIL ", r1.stdout + r2.stdout, re.M)
    L.check("a.correct_passes", ok_a, "two seeds (one of them fresh), all lines PASS" if ok_a else (r1.stdout + r1.stderr + r2.stdout + r2.stderr)[-600:], "check-script")

    def detect_subject(path: str) -> bool:
        return check_run(path).returncode != 0

    # b, c ---------------------------------------------------------------
    rep = mutants.run(subj, SUBJECT_RULES, detect_subject, os.path.join(tmp, "mut"), probe=_probe_factory())
    caught = rep.count("caught")
    L.check("b.faults_caught", rep.baseline_ok and caught >= 5 and not rep.survivors,
            f"caught={caught} survived={rep.count('survived')} equivalent={rep.count('equivalent')} invalid={rep.count('invalid')}"
            + (" survivors=" + ",".join(r.id for r in rep.survivors) if rep.survivors else ""), "check-script")
    eq_ids = [r.id for r in rep.results if r.status == "equivalent"]
    L.check("c.equivalent_labelled", EQUIVALENT_EXPECTED in eq_ids and caught >= 5 and EQUIVALENT_EXPECTED not in [r.id for r in rep.survivors],
            f"equivalent={eq_ids} (reported as equivalent, not as a hole)", "mutants")
    known_bad = []
    bad_dir = os.path.join(tmp, "known_bad")
    os.makedirs(bad_dir)
    with open(subj, encoding="utf-8") as f:
        src = f.read()
    for mid, rule, _line, text in mutants.variants(src, SUBJECT_RULES, max_per_rule=1):
        if rule in ("unstable", "descend", "skip", "lose_left", "lose_right", "alias", "wrong_side") and mid.endswith("#0"):
            p = os.path.join(bad_dir, rule + ".py")
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            known_bad.append(p)

    # d ------------------------------------------------------------------
    fr = os.path.join(tmp, "frozen")
    os.makedirs(fr)
    for n in ("a.py", "b.py"):
        with open(os.path.join(fr, n), "w", newline="\n") as f:
            f.write("x = 1\n")
    freeze.write(fr)
    c0 = freeze.check(fr)
    with open(os.path.join(fr, "a.py"), "w", newline="\n") as f:
        f.write("x = 2\n")
    with open(os.path.join(fr, "c.py"), "w", newline="\n") as f:
        f.write("x = 3\n")
    os.remove(os.path.join(fr, "b.py"))
    c1 = freeze.check(fr)
    L.check("d.freeze_detects_change", c0["ok"] and not c1["ok"] and c1["changed"] == ["a.py"] and c1["added"] == ["c.py"] and c1["missing"] == ["b.py"],
            f"unchanged -> ok; after edit/add/remove -> changed={c1['changed']} added={c1['added']} missing={c1['missing']}", "freeze")

    # e ------------------------------------------------------------------
    items = [f"case{i:03d}" for i in range(100)]
    s1_, s2_ = holdout.split(items, 20261201), holdout.split(list(reversed(items)), 20261201)
    s3_ = holdout.split(items, 7)
    allg = s1_["seen"] + s1_["blind"] + s1_["sealed"]
    hp = os.path.join(tmp, "split.json")
    holdout.write(hp, items, 20261201)
    first = holdout.open_sealed(hp, who="selftest")
    try:
        holdout.open_sealed(hp, who="selftest")
        refused = False
    except PermissionError:
        refused = True
    L.check("e.holdout_deterministic", s1_ == s2_ and s1_ != s3_ and sorted(allg) == items and len(set(allg)) == 100 and first == s1_["sealed"] and refused
            and {k: len(v) for k, v in s1_.items()} == {"seen": 60, "blind": 20, "sealed": 20},
            "same seed and any input order -> same split; groups disjoint and complete; sealed opens once", "holdout")

    # f ------------------------------------------------------------------
    grab = "b = bytearray(%d * 1024 * 1024); b[::4096] = bytes(len(b[::4096])); print('allocated', len(b))"
    if sys.platform == "darwin":                  # macOS does not enforce a per-process memory cap (RLIMIT_AS): not run, said so (not a pass)
        L.info("f.memory_cap", "NOTRUN: this OS has no enforceable per-process memory cap (macOS ignores RLIMIT_AS)", "memcap")
    else:
        over = run_capped([sys.executable, "-B", "-c", grab % 300], 0.2, 60)
        inside = run_capped([sys.executable, "-B", "-c", grab % 30], 0.2, 60)
        slow = run_capped([sys.executable, "-B", "-c", "import time; time.sleep(30)"], 0.2, 1.5)
        ok_f = over.cap_applied and over.returncode != 0 and over.mem_exceeded and "allocated" not in over.stdout \
            and inside.returncode == 0 and "allocated" in inside.stdout and slow.timed_out and slow.elapsed < 15
        L.check("f.memory_cap", ok_f, f"cap 200 MB: taking 300 MB -> stopped (rc={over.returncode}, peak={over.peak_mb and round(over.peak_mb)} MB); "
                f"taking 30 MB -> ran; sleeping child stopped by timeout after {slow.elapsed:.1f}s", "memcap")

    # g ------------------------------------------------------------------
    good_copy = subj

    def detect_checker(path: str) -> bool:
        """the faulty check script is noticed when it no longer passes the good subject or no longer fails a known-bad one"""
        if check_run(good_copy, path).returncode != 0:
            return True
        return any(check_run(b, path).returncode == 0 for b in known_bad)

    rep2 = mutants.run(chk, CHECKER_RULES, detect_checker, os.path.join(tmp, "mut2"))
    L.check("g.checker_faults_noticed", rep2.baseline_ok and rep2.count("caught") >= 3,
            f"faults in the check script: caught={rep2.count('caught')} survived={rep2.count('survived')} "
            f"({','.join(r.id for r in rep2.survivors) or 'none'}) over {len(known_bad)} known-bad subjects", "mutants")
    for r in rep2.survivors:   # a survivor is either overlap between lines or a hole in the set of known-bad subjects: it is reported, not hidden
        L.finding(f"g.survivor.{r.id}", "the check script with this fault still flags every known-bad subject: other lines overlap, or the known-bad set lacks a fault only this line catches", "mutants")

    # h ------------------------------------------------------------------
    o1, o2 = io.StringIO(), io.StringIO()
    H1 = Lines("x", argv=["--quick"], out=o1)
    H1.line("X1", slow=True)(lambda c: True)
    H1.line("X2")(lambda c: None)
    rc1 = H1.finish()
    H2 = Lines("x", argv=[], out=o2)
    H2.require("X0", False, "system not running")
    H2.line("X3")(lambda c: True)
    rc2 = H2.finish()
    t1, t2 = o1.getvalue(), o2.getvalue()
    L.check("h.lines_semantics", rc1 == 1 and rc2 == 1 and "PASS X1" not in t1 and "INFO X1 SKIPPED" in t1 and "FAIL X2" in t1
            and "PASS X3" not in t2 and "FAIL X3" in t2,
            "a skipped line is not a pass; None = not implemented = FAIL; after a failed precondition nothing passes", "lines")

    # i ------------------------------------------------------------------
    marker = "bled_selftest_marker_%d" % os.getpid()
    child = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(60)  # " + marker])
    pf = os.path.join(tmp, "child.pid")
    try:
        with open(pf, "w") as f:
            f.write(str(child.pid))
        refused = stop_own(pf, "some_other_work_dir") == "refused" and child.poll() is None
        stopped = stop_own(pf, marker) == "stopped"
        try:
            child.wait(10)
        except subprocess.TimeoutExpired:
            pass
        L.check("i.stop_by_pid_only", refused and stopped and child.poll() is not None, "wrong marker -> refused (still alive); own marker -> stopped", "memcap")
    finally:
        if child.poll() is None:
            child.kill()

    # j ------------------------------------------------------------------
    ja, jb, jc = (os.path.join(tmp, n) for n in ("decl.json", "veri.json", "same.json"))
    check_run(subj, chk, "--seed", "5", "--json", ja)
    check_run(os.path.join(bad_dir, "unstable.py"), chk, "--seed", "6", "--json", jb)
    check_run(subj, chk, "--seed", "5", "--json", jc)
    from . import compare as _cmp
    diffs = [ln for ln in _cmp.compare(ja, jb) if ln.startswith("DIFF")]
    same = _cmp.compare(ja, jc)
    L.check("j.compare_reports", len(diffs) == 1 and diffs[0].startswith("DIFF S3 ") and any(ln.startswith("FINDING compare.same_seed") for ln in same),
            f"declared vs a re-run on a different subject: {diffs[0][:60] if diffs else 'no difference found'}; same seed twice is flagged", "compare")
