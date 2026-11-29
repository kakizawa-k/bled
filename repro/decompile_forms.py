"""Measure the 64 documented fixtures with the public reader, emitter, emit CLI and reference VM.

Run from any folder. --json prints each observation and its diagnostics. --check-docs compares
fresh per-row verdicts with the two checked-in tables. No database, network or native runtime.
"""
import argparse
import ast
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import textwrap

from _common import load_bled, REPO_ROOT
from _decompile_forms import CASES

ROOT = Path(REPO_ROOT)
EXAMPLE = ROOT / "examples" / "notes"
OP = "op_0000000a01"
ROW = {"id": "1", "title": "fixture"}
DB = {"list_notes": {"status": 0, "cols": ["", json.dumps([ROW])]}}
READ = "db.rows('list_notes', [user.tenant_id], ['text', 'text'])"


def source_for(case):
    body = "user = flow.ctx()\n"
    if case.name == "rows":
        body += case.code + "\nrows = value\n"
    else:
        body += "rows = " + READ + "\n" + case.code + "\n"
    if case.name != "main.return":
        body += "flow.end(branch='ok', v={'items': [rows, value]})\n"
    source = "def main():\n" + textwrap.indent(body, "    ")
    return source + ("\n" + case.proc + "\n" if case.proc else "")


def contract_for(base, source):
    from bled.flow.check_figure import BUILTINS, part_ids_of_method

    parts = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Name) and fn.id in BUILTINS:
            parts.add("lib.bi." + fn.id)
        elif isinstance(fn, ast.Attribute):
            parts.update(part_ids_of_method(fn.attr))
    return dict(base, parts=sorted(parts))


def cli_emit(tmp, contract, flow):
    from bled import cli

    cp, fp = tmp / "op.contract.json", tmp / "op.flow.json"
    cp.write_text(json.dumps(contract), encoding="utf-8")
    fp.write_text(json.dumps(flow), encoding="utf-8")
    log = io.StringIO()
    with contextlib.redirect_stderr(log), contextlib.redirect_stdout(log):
        rc = cli.main(["emit", str(cp), str(fp), "--out", str(tmp)])
    mouth = tmp / (OP + ".mouth.blex")
    if rc == 0:
        return mouth.read_bytes(), ""
    if mouth.exists():
        raise RuntimeError("emit wrote a mouth despite reporting failure")
    return None, log.getvalue().strip()


def execute(raw, lib, exprno, expected):
    from bled import runref

    run = runref.run_mouth(raw, lib, {"method": "GET", "path": "/notes"}, DB, exprno)
    if run["verify"][0] or run["stop"] or run["status"] != 200:
        return "verify=%r stop=%r status=%r" % (run["verify"], run["stop"], run["status"])
    calls = run["calls"]
    if [n for n, args in calls] != [10, exprno["list_notes"]] or calls[-1][1] != [b"t1"]:
        return "unexpected DB calls: %r" % (calls,)
    try:
        body = json.loads(run["body"])
    except (ValueError, UnicodeError) as exc:
        return "invalid response JSON: " + str(exc)
    want = {"items": [[ROW], expected]}
    if json.dumps(body, sort_keys=True) != json.dumps(want, sort_keys=True):
        return "expected %r, got %r" % (want, body)
    return ""


def measure(case, base, meta, lib, tmp):
    from bled.decompile import from_python as fp, to_python as tp
    from bled.emit import emit as em

    result = dict(form=case.name, expected_value=case.expected, read="fail", emit="-", cli="-", run="-", details={})
    source = source_for(case)
    try:
        flow = fp.from_python(source, meta)
        view, back_meta, stats = tp.to_python(flow)
        back = fp.from_python(view, back_meta)
        if stats["raw"] or stats["raw_step"] or tp.canon(flow) != tp.canon(back):
            result["details"]["read"] = "raw fallback or unequal typed JSON"
            return result
    except (fp.Unreadable, tp.RoundTripError) as exc:
        result["details"]["read"] = str(exc)
        return result
    result["read"] = "yes"
    contract = contract_for(base, source)
    exprno = em.default_exprno(contract)
    raw = None
    try:
        raw, _ = em.emit(contract, back, exprno)
        result["emit"] = "yes"
    except em.EmitError as exc:
        result["emit"] = "no"
        result["details"]["emit"] = str(exc)
    cli_raw, why = cli_emit(tmp, contract, back)
    if cli_raw is None:
        result["cli"] = "no"
        result["details"]["cli"] = why
    elif cli_raw != raw:
        raise RuntimeError(case.name + ": CLI output differs from emitter bytes")
    else:
        result["cli"] = "yes"
    if raw is not None:
        why = execute(raw, lib, exprno, case.expected)
        result["run"] = "fail" if why else "yes"
        if why:
            result["details"]["run"] = why
    return result


def table_row(n, case, result):
    snippet = case.code + ("\n" + case.proc if case.proc else "")
    code = "<br>".join(f"`{line.strip()}`" for line in snippet.splitlines())
    cells = (str(n), f"`{case.name}`", code, *[result[k] for k in ("read", "emit", "cli", "run")])
    return "| " + " | ".join(cells) + " |"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="show observations and full refusal reasons")
    parser.add_argument("--check-docs", action="store_true", help="check both languages against the run")
    args = parser.parse_args()
    with contextlib.redirect_stdout(sys.stderr):
        load_bled(REPO_ROOT)
    from bled.decompile import to_python as tp
    from bled.emit import emit as em

    if len(CASES) != 64 or len({c.name for c in CASES}) != 64:
        raise ValueError("the inventory must contain 64 distinct form IDs")
    base = json.loads((EXAMPLE / (OP + ".contract.json")).read_text(encoding="utf-8"))
    meta = tp.meta_of(json.loads((EXAMPLE / (OP + ".flow.json")).read_text(encoding="utf-8")))
    lib = em.real_lib()[0]
    results = []
    with tempfile.TemporaryDirectory() as folder:
        for case in CASES:
            tmp = Path(folder) / case.name
            tmp.mkdir()
            results.append(measure(case, base, meta, lib, tmp))
    rows = [table_row(i, case, res) for i, (case, res) in enumerate(zip(CASES, results), 1)]
    totals = {k: sum(r[k] == "yes" for r in results) for k in ("read", "emit", "cli", "run")}
    if args.json:
        print(json.dumps(dict(forms=results, totals=totals), indent=2, ensure_ascii=False))
    else:
        print("\n".join(rows))
        print("RESULT forms=64 " + " ".join(f"{k}={v}" for k, v in totals.items()))
    ok = all(r["read"] == "yes" and r["run"] != "fail" for r in results)
    if args.check_docs:
        for doc in ("decompile_forms.md", "decompile_forms.ja.md"):
            lines = (ROOT / "docs" / doc).read_text(encoding="utf-8").splitlines()
            recorded = [line for line in lines if line.startswith("| ") and line.split("|")[1].strip().isdigit()]
            if recorded != rows:
                print(f"{doc}: the recorded rows differ from this run", file=sys.stderr)
                ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
