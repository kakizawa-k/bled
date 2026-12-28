"""python -m bled.measure <command>

  init <name> --dir D [--lang en|ja]    make a measurement dir (instructions, lines, check script, notes, handoff) from the templates
  freeze <dir> [--check]                 write FROZEN.json (sha256 of every tool file) / list what changed since
  holdout <items.txt> --seed N --out F   split a list of cases (one per line) into seen / blind / sealed
  mutants --source F --cmd "..."         put faults into F one at a time and see whether the check notices
  memwatch [--once]                      watch free memory, raise a flag file before it runs out
  compare declared.json verified.json    list the lines whose verdict differs between the builder's run and the re-run (--json files)
  selftest                               show that the tools above do what they claim (a small sample measurement)
"""
from __future__ import annotations

import os
import shutil
import sys

CMDS = ("init", "freeze", "holdout", "mutants", "memwatch", "compare", "selftest")


def templates_dir() -> str:
    """Both entry points use the templates installed with this package."""
    override = os.environ.get("BLED_TEMPLATES")
    bundled = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "measure_templates")
    src = override or bundled
    if not os.path.isfile(os.path.join(src, "run_checks.py")):
        raise SystemExit("missing run_checks.py in the measurement templates. Check BLED_TEMPLATES or reinstall.")
    return src


def cmd_init(argv: list[str]) -> int:
    import argparse
    import time
    p = argparse.ArgumentParser(prog="bled.measure init")
    p.add_argument("name")
    p.add_argument("--dir", default=".", help="parent folder; the measurement folder <dir>/<name> is created")
    p.add_argument("--lang", default="en", choices=("en", "ja"))
    a = p.parse_args(argv)
    if not a.name.strip() or not a.name.isprintable() or a.name in (".", "..") or any(c in a.name for c in ('/', '\\', '"')):
        p.error("use a folder name for the measurement and --dir for its parent")
    src = templates_dir()
    dst = os.path.join(a.dir, a.name)
    if os.path.islink(dst) or os.path.isjunction(dst) or (os.path.exists(dst) and (not os.path.isdir(dst) or os.listdir(dst))):
        print(f"refusing: {dst} exists and is not empty", file=sys.stderr)
        return 2
    os.makedirs(dst, exist_ok=True)
    made = []
    if os.environ.get("BLED_TEMPLATES"):
        files = os.listdir(src)
    else:
        files = [name + suffix for name in ("HANDOFF", "INSTRUCTIONS", "LINES", "notes")
                 for suffix in (".md", ".ja.md")] + ["run_checks.py"]
    for fn in sorted(files):
        s = os.path.join(src, fn)
        if not os.path.isfile(s) or fn.startswith("."):
            continue
        base, ext = os.path.splitext(fn)
        is_ja = base.endswith(".ja")
        has_ja = os.path.exists(os.path.join(src, base + ".ja" + ext))
        if is_ja and a.lang != "ja":
            continue                                   # X.md / X.ja.md: copy the one asked for; files with no .ja twin are always copied
        if not is_ja and has_ja and a.lang == "ja":
            continue
        out = fn.replace(".ja", "") if is_ja else fn
        with open(s, encoding="utf-8") as f:
            text = f.read().replace("{{NAME}}", a.name).replace("{{DATE}}", time.strftime("%Y-%m-%d"))
        with open(os.path.join(dst, out), "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
        made.append(out)
    print(f"made {dst}: {', '.join(made)}")
    script = os.path.join(dst, "run_checks.py")
    print(f'Fill in LINES.md and INSTRUCTIONS.md, then run python "{script}" with Bled installed or on PYTHONPATH.')
    return 0


def cmd_freeze(argv: list[str]) -> int:
    from . import freeze
    if not argv or argv[0].startswith("-"):
        print("usage: freeze <dir> [--check]", file=sys.stderr)
        return 2
    root = argv[0]
    if "--check" in argv[1:]:
        try:
            r = freeze.check(root)
        except FileNotFoundError:
            print(f"FAIL freeze.check {root} was never frozen")
            return 1
        for k in ("changed", "missing", "added"):
            for f in r[k]:
                print(f"FAIL freeze.{k} {f}")
        print(("PASS" if r["ok"] else "FAIL") + f" freeze.check total_frozen={r['total_frozen'][:16]}")
        return 0 if r["ok"] else 1
    rec = freeze.write(root)
    print(f"frozen {len(rec['files'])} files, total sha256 {rec['total']}")
    return 0


def cmd_holdout(argv: list[str]) -> int:
    import argparse
    from . import holdout
    p = argparse.ArgumentParser(prog="bled.measure holdout")
    p.add_argument("items", help="text file, one case per line")
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--fractions", default="0.6,0.2,0.2", help="seen,blind,sealed")
    a = p.parse_args(argv)
    with open(a.items, encoding="utf-8") as f:
        items = [ln.strip() for ln in f if ln.strip()]
    rec = holdout.write(a.out, items, a.seed, tuple(float(x) for x in a.fractions.split(",")))
    print(f"split {len(items)} cases with seed {a.seed}: {rec['n']} -> {a.out}  (do not look inside blind/sealed until the tools are frozen)")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    c, rest = argv[0], argv[1:]
    if c == "init":
        return cmd_init(rest)
    if c == "freeze":
        return cmd_freeze(rest)
    if c == "holdout":
        return cmd_holdout(rest)
    if c == "mutants":
        from . import mutants
        return mutants.main(rest)
    if c == "memwatch":
        from . import memwatch
        return memwatch.main(rest)
    if c == "compare":
        from . import compare
        return compare.main(rest)
    if c == "selftest":
        from . import selftest
        return selftest.run(rest)
    print(f"unknown command {c!r}; one of: {', '.join(CMDS)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
