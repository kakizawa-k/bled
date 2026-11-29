"""Compile and run standalone Swift and TypeScript with independent inputs."""

import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
from shutil import which
import sys
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_swift_ts import KINDS, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import MissingReference, ReferenceError, call
from layer3_scalar_compiled import INT_RANGES, REAL, _decode


NODE = ("node", "--disable-wasm-trap-handler", "--max-old-space-size=128")
TS_DRIVER = """const {readFileSync} = require("node:fs");
const {bound} = require("./build/contract.js");
for (const value of JSON.parse(readFileSync(0, "utf8"))) {
    console.log(JSON.stringify(bound(value)));
}
"""


def _tsc():
    configured = os.environ.get("BLED_TYPESCRIPT_TSC")
    if configured:
        script = Path(configured)
        if not script.is_absolute() or not script.is_file():
            raise MissingReference("absolute TypeScript CLI script in BLED_TYPESCRIPT_TSC")
        return [*NODE, script]
    executable = which("tsc.cmd" if sys.platform == "win32" else "tsc")
    if executable is None:
        raise MissingReference("tsc or absolute BLED_TYPESCRIPT_TSC script")
    return [executable]


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    with TemporaryDirectory() as folder:
        work = Path(folder)
        if target == "swift":
            return call(["swiftc", "--version"], work)[0].splitlines()[0]
        if target == "typescript":
            compiler = call([*_tsc(), "--version"], work)[0].strip()
            node = call([*NODE, "--version"], work)[0].strip()
            return f"tsc {compiler} / Node {node}"
    raise ValueError(f"unknown Swift/TypeScript scalar target {target}")


def _swift(source, inputs, real, boolean, work):
    dtype = "Double" if real else "Int64"
    result = "Bool" if boolean else dtype
    driver = (f"let bound: ({dtype}) -> {result} = observe\n"
              "while let line = readLine() {\n"
              f"    guard let value = {dtype}(line) else {{ fatalError(\"wrong scalar input\") }}\n"
              "    print(bound(value))\n}\n")
    (work / "unit.swift").write_bytes(source.encode("utf-8"))
    (work / "main.swift").write_text(driver, encoding="ascii")
    native = work / "driver.exe"
    call(["swiftc", "unit.swift", "main.swift", "-o", native], work)
    wire = "".join(f"{value}\n" for value in inputs)
    return call([native], work, wire)[0]


def _typescript(source, inputs, boolean, work):
    result = "boolean" if boolean else "number"
    contract = ('import {observe} from "./unit";\n'
                f"export const bound: (x: number) => {result} = observe;\n")
    (work / "unit.ts").write_bytes(source.encode("utf-8"))
    (work / "contract.ts").write_text(contract, encoding="ascii")
    (work / "driver.cjs").write_text(TS_DRIVER, encoding="ascii")
    call([*_tsc(), "--strict", "--noEmitOnError", "--target", "ES2020", "--module", "commonjs",
          "--outDir", "build", "unit.ts", "contract.ts"], work)
    return call([*NODE, "driver.cjs"], work, json.dumps(inputs))[0]


def execute(target, source, kind, inputs):
    """Execute a real compiler's output, with independently typed observations."""
    if target not in TARGETS or kind not in KINDS:
        raise ValueError(f"unsupported scalar output {target}/{kind}")
    guard_input(source, 4096, "Swift/TypeScript scalar source")
    if len(inputs) > 256:
        raise ValueError("expected at most 256 scalar inputs")
    real, boolean = kind in REAL, kind == "bounded-predicate"
    if real:
        valid = all(type(x) in (int, float) and abs(x) <= 2**31 for x in inputs)
    else:
        lo, hi = INT_RANGES[kind]
        valid = all(type(x) is int and lo <= x <= hi for x in inputs)
    if not valid:
        raise ValueError(f"expected in-range {kind} inputs")
    with TemporaryDirectory() as folder:
        work = Path(folder)
        out = (_swift(source, inputs, real, boolean, work) if target == "swift"
               else _typescript(source, inputs, boolean, work))
    return _decode(out, len(inputs), real, boolean)


def controls(targets=TARGETS):
    """Check signed extremes, fractional precision, and compiled contract faults."""
    cap = 2**30
    maximum = 2**31 - 1
    observations = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [1 - 3 * cap, 1 - 2 * cap, 1 - cap]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [cap - 1, 2 * cap - 1, 3 * cap - 1]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [8, 9, 10, maximum], [600, 600, 2, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}, [8, 9, 10, maximum], [600, 2, 2, 2]),
        ("current", {"n": 3}, [-0.125, 0.1, 2.0], [-0.375, 0.30000000000000004, 6]),
        ("derivative", {"n": 8}, [-0.125, 0.1, 2.0], [-1, 0.8, 16]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 15], [False, False, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
    )
    for target in targets:
        for kind, args, inputs, expected in observations:
            if not same(execute(target, emit(Plan(kind, args), target), kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary or mutation result")

        code = emit(Plan("subtract", {"n": 9}), target)
        changed = code.replace(" - 9", " + 9")
        if changed == code or not same(execute(target, changed, "subtract", [-1, 0, 9]), [8, 9, 18]):
            raise ValueError(f"{target}: the addition fault did not change the actual output")

        wrong_boolean = emit(Plan("counter", {"n": 0}), target)
        try:
            execute(target, wrong_boolean, "bounded-predicate", [0, 1])
        except ReferenceError:
            pass
        else:
            raise ValueError(f"{target}: numeric output was accepted under the Boolean contract")

        bad_number = ("public func observe(_ x: Int64) -> Double { return 0.125 }\n" if target == "swift"
                      else "export function observe(x: number): number { return 0.125; }\n")
        try:
            execute(target, bad_number, "counter", [1])
        except ReferenceError:
            pass
        else:
            raise ValueError(f"{target}: a fractional result was accepted under the integer contract")


def main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    targets = tuple(dict.fromkeys(args.targets))
    records = seed("scalar-swift-ts", KINDS, targets, emit, execute, runtime, lambda: controls(targets))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} distinct Swift and TypeScript scalar program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 240, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
