"""Execute a JavaScript source circuit with Quantastica's statevector simulator."""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import quantum_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, call
from layer3_evidence import digest, input_digest


DRIVER = """const {readFileSync} = require("node:fs");
const measureRegister = require("./unit.cjs");
const indices = JSON.parse(readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(indices.map(index => measureRegister(index))));
"""
NODE_OPTIONS = ("--disable-wasm-trap-handler", "--max-old-space-size=128")


def examples():
    inputs, expected = vectors("quantum")
    return [dict(language="javascript", kind="quantum", sources=[quantum_inputs.source(7), quantum_inputs.source(8)],
                 inputs=inputs, expected=expected)]


@lru_cache(maxsize=1)
def runtime(language):
    if language not in quantum_inputs.TARGETS:
        raise ValueError(f"unknown quantum source language {language}")
    script = ('const pkg = require("quantum-circuit/package.json");\n'
              'process.stdout.write(`Node ${process.version} / quantum-circuit ${pkg.version}`);\n')
    with TemporaryDirectory() as temp:
        try:
            return call(["node", *NODE_OPTIONS, "-e", script], Path(temp))[0].strip()
        except ReferenceError as exc:
            if "Cannot find module 'quantum-circuit/package.json'" in str(exc):
                raise MissingReference("quantum-circuit on Node's module search path") from exc
            raise


def _bit(value):
    return type(value) is int and value in (0, 1)


def native(language, source, indices):
    """Measure the original circuit, with explicit out-of-range observations."""
    if language not in quantum_inputs.TARGETS:
        raise ValueError(f"unknown quantum source language {language}")
    guard_input(source, 4096, "JavaScript quantum source")
    if len(indices) > 256 or any(type(i) is not int or not 0 <= i <= 256 for i in indices):
        raise ValueError("expected at most 256 register indices between 0 and 256")
    runtime(language)
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "unit.cjs").write_bytes(source.encode("utf-8"))
        (work / "driver.cjs").write_text(DRIVER, encoding="ascii")
        out, _ = call(["node", *NODE_OPTIONS, "driver.cjs"], work, json.dumps(indices))
    try:
        observed = json.loads(out)
    except ValueError as exc:
        raise ReferenceError("JavaScript: invalid JSON circuit observations") from exc
    if type(observed) is not list or len(observed) != len(indices):
        raise ReferenceError("JavaScript: expected one observation per register index")
    for row in observed:
        if type(row) is not list or len(row) != 2 or not _bit(row[0]) or not (_bit(row[1]) or row[1] == "out-of-range"):
            raise ReferenceError("JavaScript: expected a measured bit and a measured or missing probe bit")
    return observed


def _require_refusal(source):
    try:
        lower(read("javascript", source))
    except Unsupported:
        return
    raise ValueError("JavaScript: accepted a circuit outside the zero-state measurement profile")


def controls():
    """Check register boundaries, missing measurements, and native fault gates."""
    probes = [0, 1, 7, 8, 9, 256]
    for count in (1, 9):
        code = quantum_inputs.source(count)
        plan = lower(read("javascript", code))
        expected = [[0, 0 if i < count else "out-of-range"] for i in probes]
        if plan != Plan("quantum", {"n": count}) or not same([plan.execute(i) for i in probes], expected):
            raise ValueError("JavaScript: Bled changed the register width or probe boundary")
        if not same(native("javascript", code, probes), expected):
            raise ValueError("JavaScript: simulator changed the register width or probe boundary")

    source = quantum_inputs.source(9)
    gate = source.replace('    circuit.addMeasure(0,', '    circuit.addGate("x", 0, 0);\n    circuit.addMeasure(0,')
    nonzero = source.replace("circuit.run();", "circuit.run([1]);")
    phase = source.replace('    circuit.addMeasure(0,', '    circuit.addGate("z", 0, 0);\n    circuit.addMeasure(0,')
    for changed in (gate, nonzero):
        if not same(native("javascript", changed, [0, 1, 9]), [[1, 1], [1, 0], [1, "out-of-range"]]):
            raise ValueError("JavaScript: native simulator did not observe the prepared one bit")
    for changed in (gate, nonzero, phase, source.replace("index < count", "index <= count"),
                    source.replace('addMeasure(0, "primary"', 'addMeasure(1, "primary"'),
                    source.replace("const count = 9", "const count = 10")):
        if changed == source:
            raise ValueError("JavaScript: could not plant a circuit fault")
        _require_refusal(changed)


def measure():
    """Produce a native source receipt independently of all output runtimes."""
    example, = examples()
    language, kind = example["language"], example["kind"]
    code, inputs, expected = example["sources"], example["inputs"], example["expected"]
    units = [read(language, item) for item in code]
    plans = [lower(unit) for unit in units]
    if plans != [Plan(kind, {"n": 7}), Plan(kind, {"n": 8})]:
        raise ValueError("JavaScript: did not capture both register widths")
    bled = [[plan.execute(x) for x in inputs] for plan in plans]
    observed = [native(language, item, inputs) for item in code]
    if not same(observed, expected) or not same(bled, expected) or same(observed[::-1], expected):
        raise ValueError("JavaScript: source, Bled, oracle or swapped-width check differs")
    controls()
    return [dict(language=language, kind=kind, source_runtime=runtime(language),
                 source_sha256=list(map(digest, code)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=observed)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure()
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("JavaScript statevector source and quantum controls matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
