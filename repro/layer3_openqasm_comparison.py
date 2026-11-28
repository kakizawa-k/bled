"""Measure original and generated OpenQASM 3 conditional measurements locally."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import sys

from bled.ingest import openqasm_comparison as comparison, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_evidence import digest, input_digest


TARGETS = comparison.TARGETS
KIND = comparison.KIND
FAMILY = "predicate-openqasm"
MAX_AMOUNT = comparison.MAX_AMOUNT
SHOTS = 3


def examples():
    inputs, expected = vectors(KIND)
    return [dict(language="openqasm", kind=KIND, inputs=inputs, expected=expected,
                 sources=[comparison.source("openqasm", threshold) for threshold in (7, 8)])]


def native(source, inputs):
    """Bind raw integers and decode actual scalar measurement bits."""
    from braket.default_simulator import StateVectorSimulator
    from braket.ir.openqasm import Program

    if not isinstance(source, str) or len(source) > 4096 or len(inputs) > 128:
        raise ReferenceError("OpenQASM source or input batch is out of bounds")
    if any(type(amount) is not int or not 0 <= amount <= MAX_AMOUNT for amount in inputs):
        raise ReferenceError("OpenQASM input must be a nonnegative int32")
    simulator = StateVectorSimulator()
    result = []
    for amount in inputs:
        program = Program(source=source, inputs={"amount": amount})
        shots = simulator.run(program, shots=SHOTS).measurements
        if type(shots) is not list or len(shots) != SHOTS or any(
            type(row) is not list or len(row) != 1 or type(row[0]) is not str
            or row[0] not in ("0", "1") for row in shots
        ):
            raise ReferenceError("expected one native OpenQASM bit per shot")
        bit = shots[0][0]
        if any(row[0] != bit for row in shots):
            raise ReferenceError("OpenQASM circuit produced inconsistent shots")
        result.append(bit == "1")
    return result


def execute(target, source, kind, inputs):
    if target not in TARGETS or kind != KIND:
        raise ValueError("expected an OpenQASM predicate target")
    return native(source, inputs)


def runtime(target):
    if target not in TARGETS:
        raise ValueError("expected an OpenQASM runtime")
    package = "amazon-braket-default-simulator"
    return f"{package} {version(package)} (local state vector)"


def _probes():
    yield ">=", 0, [True] * 6
    yield ">=", 9, [False, False, True, True, True, True]
    yield ">", 9, [False, False, False, True, True, True]
    yield ">=", MAX_AMOUNT, [False, False, False, False, False, True]
    yield ">", MAX_AMOUNT, [False] * 6


def _inputs():
    return [0, 8, 9, 10, MAX_AMOUNT - 1, MAX_AMOUNT]


def source_controls():
    inputs = _inputs()
    for op, threshold, expected in _probes():
        authored = comparison.source("openqasm", threshold)
        source = authored if op == ">=" else authored.replace(">=", ">")
        if not same(native(source, inputs), expected):
            raise ValueError("original OpenQASM comparison differs at a boundary")
        if op == ">=":
            plan = lower(read("openqasm", source))
            if plan != Plan(KIND, {"op": op, "n": threshold}) or not same(
                [plan.execute(amount) for amount in inputs], expected
            ):
                raise ValueError("OpenQASM lowering lost the comparison threshold")

    correct = comparison.source("openqasm", 9)
    phase_only = correct.replace("x q;", "z q;")
    if not same(native(phase_only, inputs), [False] * len(inputs)):
        raise ValueError("the native measurement missed replacement of the X gate")
    for changed in (phase_only, correct.replace(">=", ">"), correct.replace("[32]", "[31]"),
                    correct.replace(">= 9", f">= {MAX_AMOUNT + 1}")):
        try:
            lower(read("openqasm", changed))
        except ValueError:
            continue
        raise ValueError("OpenQASM lowering accepted a circuit outside the source profile")


def controls(targets=TARGETS):
    for target in targets:
        inputs = _inputs()
        for op, threshold, expected in _probes():
            plan = Plan(KIND, {"op": op, "n": threshold})
            if not same([plan.execute(amount) for amount in inputs], expected) or not same(
                execute(target, comparison.emit(plan, target), KIND, inputs), expected
            ):
                raise ValueError("generated OpenQASM comparison differs at a boundary")
        source = comparison.emit(Plan(KIND, {"op": ">", "n": 9}), target)
        wide = source.replace("qubit q;", "qubit[2] q;").replace("bit observed;", "bit[2] observed;")
        wide = wide.replace("x q;", "x q[0];")
        for mutant, amounts in ((wide, [10]), (source, [-1]), (source, [MAX_AMOUNT + 1]), (source, [True])):
            try:
                execute(target, mutant, KIND, amounts)
            except ReferenceError:
                continue
            raise ValueError("OpenQASM adapter accepted an invalid input or multi-bit observation")


def measure():
    sample, = examples()
    language, sources = sample["language"], sample["sources"]
    inputs, expected = sample["inputs"], sample["expected"]
    units = [read(language, source) for source in sources]
    plans = [lower(unit) for unit in units]
    if plans != [Plan(KIND, {"op": ">=", "n": threshold}) for threshold in (7, 8)]:
        raise ValueError("OpenQASM source lost either threshold")
    bled = [[plan.execute(amount) for amount in inputs] for plan in plans]
    observed = [native(source, inputs) for source in sources]
    if not same(bled, expected) or not same(observed, expected) or same(*observed):
        raise ValueError("original OpenQASM, Bled, and fixed vectors disagree")
    source_controls()
    return [dict(language=language, kind=KIND, source_runtime=runtime(language),
                 source_sha256=list(map(digest, sources)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=observed)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed-target", action="store_true")
    args = parser.parse_args()
    if args.seed_target:
        from layer3_patterns import seed

        receipts = seed(FAMILY, (KIND,), TARGETS, comparison.emit, execute, runtime, controls)
    else:
        receipts = measure()
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native OpenQASM program pairs matched")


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
