"""Compare the public layer-one fixtures against independent executions."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from layer1 import ROOT, cases
import layer2_extended
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from bled import ingest
from bled.ingest.observe import lower, Unsupported
from layer2_inputs import vectors
from layer2_reference import reference, version, MissingReference, ReferenceError


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def measure(row):
    key = row["id"]
    report = {"id": key}
    sources = [row["source"].replace("~", value) for value in (row["old"], row["changed"])]
    try:
        plans = []
        for source in sources:
            unit = ingest.read(key, source)
            if not ingest.verify(key, source, unit):
                raise ValueError("source unit did not verify")
            plans.append(lower(unit))
    except Unsupported as exc:
        return dict(report, status="UNSUPPORTED", reason=str(exc))
    except ingest.ToolUnavailable as exc:
        return dict(report, status="ENV", reason=str(exc))
    kind = plans[0].kind
    data, expected = vectors(kind)
    actual = [[plan.execute(value) for value in data] for plan in plans]
    report.update(kind=kind, plans=[p.args for p in plans], bled=actual)
    if not same(actual, expected):
        return dict(report, status="MISMATCH", reason="Bled differs from the boundary oracle")
    try:
        with TemporaryDirectory() as temp:
            report["version"] = version(key, Path(temp))
        if key == "ladder":
            rejected = []
            for src in sources:
                try:
                    reference(key, src, kind, data)
                except layer2_extended.RejectedFixture as exc:
                    rejected.append(str(exc))
            if len(rejected) != 2:
                raise ValueError("expected the published rung pair to fail PLCopen schema validation")
            repaired = [s.replace("<connectionPointOut/>", '<connectionPointOut formalParameter="OUT"/>', 1)
                        for s in sources]
            corrected = [lower(ingest.read(key, s)) for s in repaired]
            reference_values = [reference(key, s, kind, data) for s in repaired]
            bled_values = [[plan.execute(v) for v in data] for plan in corrected]
            if not (same(bled_values, expected) and same(reference_values, expected)
                    and not same(reference_values[0], bled_values[1]) and not same(reference_values[1], bled_values[0])):
                return dict(report, status="MISMATCH", reason="corrected PLCopen rung disagrees")
            return dict(report, status="REPAIRED", reason=rejected[0], original_rejections=rejected,
                        corrected={"sources":repaired,"reference":reference_values,"bled":bled_values})
        report["reference"] = [reference(key, src, kind, data) for src in sources]
    except layer2_extended.NoReference as exc:
        return dict(report, status="NO_REFERENCE", reason=str(exc))
    except MissingReference as exc:
        return dict(report, status="ENV", reason=str(exc))
    except ReferenceError as exc:
        return dict(report, status="ERROR", reason=str(exc))
    if not same(report["reference"], expected):
        return dict(report, status="MISMATCH", reason="reference differs from the boundary oracle")
    if same(actual[1], report["reference"][0]) or same(actual[0], report["reference"][1]):
        return dict(report, status="MISMATCH", reason="crossed plans escaped detection")
    return dict(report, status="PASS")


def dump_record(record):
    # One complete observation per line keeps version and operand diffs local.
    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))
    rows = ",\n".join("    " + encode(row) for row in record["cases"])
    vectors = ",\n".join("    " + encode(k) + ": " + encode(v) for k, v in record["observations"].items())
    return '{\n  "cases": [\n' + rows + '\n  ],\n  "observations": {\n' + vectors + '\n  }\n}\n'


def main(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite", choices=("original","extended","apple","industrial","database","windows"), help="run one CI toolchain group")
    p.add_argument("--case", choices=[r["id"] for r in cases()])
    p.add_argument("--out", type=Path)
    p.add_argument("--check", type=Path, help="require the published status and observations on the canonical CI runner")
    args = p.parse_args(argv)
    if args.case and args.suite:
        p.error("use either --case or --suite")
    if args.case and args.check:
        p.error("--check measures the full inventory")
    reports, observations = [], {}
    def selected(key):
        if not args.suite:
            return True
        if key in ("vba","powerquery","tsql"):
            return args.suite == "windows"
        if key in ("cypher","plsql"):
            return args.suite == "database"
        if key == "metal":
            return args.suite == "apple"
        if key in ("st", "modelica", "verilogams","ladder"):
            return args.suite == "industrial"
        return (args.suite == "extended" if key in layer2_extended.IDS else args.suite == "original")

    for row in cases():
        if not selected(row["id"]):
            continue
        if args.case and args.case != row["id"]:
            continue
        try:
            report = measure(row)
        except Exception as exc:
            # One broken driver must not hide the other 81 observations.
            report = {"id": row["id"], "status": "ERROR",
                      "reason": f"{type(exc).__name__}: {exc}"[:600]}
        if "kind" in report:
            data, expected = vectors(report["kind"])
            observations[report["kind"]] = {"inputs": data, "expected": expected}
        print(report["id"], report["status"], report.get("version", ""), report.get("reason", ""), flush=True)
        reports.append(report)
    counts = dict(Counter(row["status"] for row in reports))
    print(counts)
    record = {"cases": reports, "observations": observations}
    if args.out:
        args.out.write_text(dump_record(record), encoding="utf-8")
    ok = not any(status in counts for status in ("ERROR", "MISMATCH"))
    if args.check:
        published = json.loads(args.check.read_text(encoding="utf-8"))
        if args.suite:
            published["cases"] = [r for r in published["cases"] if selected(r["id"])]
            kinds = {r["kind"] for r in published["cases"] if "kind" in r}
            published["observations"] = {k:v for k,v in published["observations"].items() if k in kinds}
        # Patch versions can change. Keep the actual versions in each CI artifact.
        for evidence in (record, published):
            for row in evidence["cases"]:
                row.pop("version", None)
        if not same(record, published):
            print("current observations differ from the published matrix")
            ok = False
    if args.case and reports[0]["status"] in ("ENV", "UNSUPPORTED", "NO_REFERENCE"):
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        sys.exit(main(sys.argv[2:]))
    if under_pressure():
        sys.exit("memory pressure flag is set")
    run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                     8, 540, cwd=str(Path.cwd()))
    print(run.stdout, end="")
    print(run.stderr, file=sys.stderr, end="")
    sys.exit(run.returncode)
