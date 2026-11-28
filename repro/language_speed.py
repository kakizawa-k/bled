"""Measure a fixed layer-two workload on the same host before and after lowering."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from layer1 import cases, ROOT
from layer2 import same, suite_for, SUITES
from layer2_inputs import vectors
import speed_predicates
from speed_scopes import ACTIVE
from layer2_reference import call
from layer2_reference import reference, version
from bled import ingest
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure

SAMPLES = 5
RESIDENT = set("x86 arm riscv sql sparql cuda opencl glsl hlsl wgsl gcode xslt xpath cypher openqasm dax tsql metal html css plsql plpgsql st ladder alloy wolfram hcl".split())


def checked_sample(action, expected):
    start = perf_counter_ns()
    actual = action()
    elapsed = perf_counter_ns() - start
    if not same(actual, expected):
        raise ValueError("timed output differs from the independent expected vector")
    return elapsed


def measure(row, proof, prepared=False):
    key, kind = row["id"], proof["kind"]
    data, (expected, _) = vectors(kind)
    source = row["source"].replace("~", row["old"])
    result = {"id": key, "kind": kind, "inputs": len(data), "source_sha256": hashlib.sha256(source.encode()).hexdigest()}
    if proof["status"] != "PASS":
        return dict(result, status=proof["status"], reason=proof["reason"])
    if not same(proof["reference"][0], expected) or not same(proof["bled"][0], expected):
        raise ValueError("invalid prerequisite evidence")
    with TemporaryDirectory() as temp:
        result["engine"] = version(key, Path(temp))
    def from_source():
        plan = lower(ingest.read(key, source))
        return [plan.execute(x) for x in data]

    def original():
        return reference(key, source, kind, data)

    if prepared:
        plan = lower(ingest.read(key, source))
        if key in speed_predicates.PROGRAMS:
            result.update(speed_predicates.bulk(key, source, plan))
        else:
            native = [0] * SAMPLES
            token = ACTIVE.set(native)
            try:
                values = original()
            finally:
                ACTIVE.reset(token)
            if not same(values, expected):
                raise ValueError("prepared reference output differs from the oracle")
            if not all(native):
                raise ValueError("missing native timer for a matched fixture")
            resident = key in RESIDENT
            def execute_bled():
                return [plan.execute(x) for x in data]
            per_input = key in {"make", "bash", "awk", "xquery", "modelica"}
            groups = [[x] for x in data] if per_input else [data]
            requests = [json.dumps([plan.kind, plan.args, group]) for group in groups]
            def launch_bled():
                values = []
                for request in requests:
                    out = call([sys.executable, "-I", "-B", ROOT / "repro/speed/plan_worker.py"], ROOT, request)[0]
                    values.extend(json.loads(out))
                return values
            task = execute_bled if resident else launch_bled
            checked_sample(task, expected)
            bled = [checked_sample(task, expected) for _ in native]
            result.update(workload="resident" if resident else "launch", count=len(data),
                          native_ns=native, bled_ns=bled)
        return dict(result, status="MEASURED")

    native_times, bled_times = [], []
    for i in range(SAMPLES + 1):
        operations = [(original, native_times), (from_source, bled_times)]
        if i % 2:
            operations.reverse()
        for action, samples in operations:
            elapsed = checked_sample(action, expected)
            if i:
                samples.append(elapsed)
    result.update(status="MEASURED", source_native_ns=native_times, source_bled_ns=bled_times)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", action="store_true", help="time the ready-to-execute workload")
    parser.add_argument("--proof", type=Path, required=True, help="fresh correctness record from this host")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--suite", choices=SUITES)
    group.add_argument("--vendor-host", action="store_true")
    group.add_argument("--case", choices=[r["id"] for r in cases()])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = json.loads(args.proof.read_text(encoding="utf-8"))["cases"]
    evidence = {r["id"]: r for r in records}
    from layer2_host import IDS
    selected = [r for r in cases() if (r["id"] in IDS if args.vendor_host else
                r["id"] == args.case if args.case else suite_for(r["id"]) == args.suite)]
    if not args.case and [r["id"] for r in selected] != [r["id"] for r in records]:
        parser.error("proof must cover the selected suite in inventory order")
    rows = []
    for row in selected:
        if under_pressure():
            raise RuntimeError("memory pressure flag is set")
        try:
            result = measure(row, evidence[row["id"]], args.prepared)
        except Exception as exc:
            result = {"id": row["id"], "status": "ERROR", "reason": str(exc)[:400]}
        print(result["id"], result["status"], result.get("reason", ""), flush=True)
        rows.append(result)
    cpu = platform.processor()
    if sys.platform.startswith("linux"):
        cpu = next((x.partition(":")[2].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                    if x.startswith("model name")), cpu)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    document = {"commit": sha, "suite": args.suite or ("workstation" if args.vendor_host else args.case),
                "run": os.environ.get("GITHUB_RUN_ID"), "os": platform.platform(), "arch": platform.machine(),
                "cpu": cpu, "python": platform.python_version(), "samples": SAMPLES, "cases": rows}
    args.out.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return int(any(r["status"] == "ERROR" for r in rows))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        sys.exit(main())
    if under_pressure():
        sys.exit("memory pressure flag is set")
    run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                     8, 1200, cwd=str(ROOT))
    print(run.stdout, end="")
    print(run.stderr, end="", file=sys.stderr)
    sys.exit(run.returncode)
