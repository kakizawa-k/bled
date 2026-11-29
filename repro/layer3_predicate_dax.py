"""Measure generated DAX predicates in the local native Excel Data Model."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled import ingest
from bled.ingest.observe import Plan, lower
from bled.ingest.predicate_dax import MAX_AMOUNT, TARGET, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import MissingReference, ReferenceError, call, version
from layer2_windows import powershell


def _require(target):
    if target != TARGET:
        raise ValueError(f"unknown DAX target: {target}")
    if sys.platform != "win32":
        raise MissingReference("Windows Excel Data Model")


@lru_cache(maxsize=1)
def runtime(target):
    _require(target)
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def execute(target, text, kind, inputs):
    """Supply rows separately and observe one native Boolean per case index."""
    _require(target)
    if kind != "predicate":
        raise ValueError(f"unknown DAX observation: {kind}")
    guard_input(text, 4096, "DAX predicate")
    if len(inputs) > 128 or any(type(value) is not int or not 0 <= value <= MAX_AMOUNT for value in inputs):
        raise ValueError("expected at most 128 nonnegative Int32 amounts")
    if not inputs:
        return []
    wire = json.dumps(inputs)
    guard_input(wire, 2048, "DAX predicate input")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "predicate.dax").write_bytes(text.encode("utf-8"))
        (work / "inputs.json").write_text(wire, encoding="ascii")
        script = Path(__file__).with_suffix(".ps1").read_text(encoding="utf-8")
        output = powershell(script, work, call)
    try:
        values = json.loads(output)
    except ValueError as exc:
        raise ReferenceError("Excel returned malformed DAX result JSON") from exc
    if type(values) is not list or len(values) != len(inputs) or any(type(value) is not bool for value in values):
        raise ReferenceError("Excel did not return one native Boolean per supplied DAX row")
    return values


def controls():
    """Challenge threshold, native type, order and Int32 boundaries."""
    plan = lower(ingest.read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts = [9, 0, 10, MAX_AMOUNT, 8, 9, MAX_AMOUNT - 1]
    expected = [False, False, True, True, False, False, True]
    if not same([plan.execute(value) for value in amounts], expected):
        raise ValueError("Bled lost the DAX control comparison")
    native = emit(plan, TARGET)
    if not same(execute(TARGET, native, "predicate", amounts), expected):
        raise ValueError("DAX lost the strict comparison, duplicate case or row order")
    changed = [native.replace(" > 9", " >= 9"), native.replace(" > 9", " > 8")]
    for mutation in changed:
        if mutation == native or not same(execute(TARGET, mutation, "predicate", amounts),
                                          [True, False, True, True, False, True, True]):
            raise ValueError("DAX threshold mutation escaped detection")
    for op, want in ((">", [False, False]), (">=", [False, True])):
        boundary = emit(Plan("predicate", {"n": MAX_AMOUNT, "op": op}), TARGET)
        if not same(execute(TARGET, boundary, "predicate", [MAX_AMOUNT - 1, MAX_AMOUNT]), want):
            raise ValueError("DAX lost a comparison at the Int32 maximum")
    expression = "'PredicateInputs'[Amount] > 9"
    for value in ("1", "BLANK()"):
        broken = native.replace(expression, value)
        if broken == native:
            raise ValueError("could not plant a non-Boolean DAX result")
        try:
            execute(TARGET, broken, "predicate", [9])
        except ReferenceError as exc:
            if "expected a native DAX Boolean" not in str(exc):
                raise
        else:
            raise ValueError("DAX accepted a numeric or blank field as Boolean")


def _main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    evidence = seed("predicate-dax", ("predicate",), (TARGET,), emit, execute, runtime, controls)
    args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(evidence)} native Excel DAX program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        _main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        outcome = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                             4, 240, cwd=str(Path.cwd()))
        print(outcome.stdout, end="")
        print(outcome.stderr, end="", file=sys.stderr)
        sys.exit(outcome.returncode)
