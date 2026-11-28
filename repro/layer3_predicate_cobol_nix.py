"""Execute emitted signed-width predicates in GnuCOBOL and Nix."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version


TARGETS = ("cobol", "nix")
MAX_AMOUNT = 2**31 - 1


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target not in TARGETS:
        raise ValueError(f"unknown predicate target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _compile(source, work):
    (work / "predicate.cob").write_bytes(source.encode("utf-8"))
    executable = work / "predicate.exe"
    call(["cobc", "-free", "-x", "-o", executable, "predicate.cob"], work)
    return executable


def _cobol(source, inputs, work):
    executable = _compile(source, work)
    results = []
    for amount in inputs:
        output, _ = call([executable], work, f"{amount}\n")
        rows = output.splitlines()
        if len(rows) != 1 or rows[0] not in ("0", "1"):
            raise ReferenceError("COBOL: expected exactly one 0/1 result line")
        results.append(rows[0] == "1")
    return results


def _nix(source, inputs, work):
    (work / "predicate.nix").write_bytes(source.encode("utf-8"))
    (work / "probe.nix").write_text(
        "{ raw }: builtins.map (import ./predicate.nix) (builtins.fromJSON raw)\n", encoding="ascii"
    )
    wire = json.dumps(inputs, separators=(",", ":"))
    guard_input(wire, 4096, "Nix predicate arguments")
    output, _ = call(["nix-instantiate", "--eval", "--strict", "--json", "probe.nix", "--argstr", "raw", wire], work)
    try:
        results = json.loads(output)
    except ValueError as exc:
        raise ReferenceError("Nix: expected a JSON Boolean result array") from exc
    if type(results) is not list or len(results) != len(inputs) or any(type(value) is not bool for value in results):
        raise ReferenceError("Nix: expected one native Boolean per input")
    return results


def execute(target, source, kind, inputs):
    """Run a predicate with host integers in the nonnegative signed int32 range."""
    if target not in TARGETS or kind != "predicate":
        raise ValueError(f"{target}: unsupported predicate observation {kind}")
    guard_input(source, 4096, "predicate source")
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 128 nonnegative int32 amounts")
    with TemporaryDirectory() as temp:
        driver = _cobol if target == "cobol" else _nix
        return driver(source, inputs, Path(temp))


def _invalid_native_input(target, source):
    with TemporaryDirectory() as temp:
        work = Path(temp)
        if target == "cobol":
            executable = _compile(source, work)
            for invalid in ("", "-1", "7.0", "true", "+9", str(MAX_AMOUNT + 1)):
                call([executable], work, invalid + "\n", allowed=(2,))
        else:
            for invalid in (True, "7", 7.0, -1, MAX_AMOUNT + 1):
                try:
                    _nix(source, [invalid], work)
                except ReferenceError:
                    continue
                raise ValueError("Nix: invalid native operand escaped detection")


def controls(targets=TARGETS):
    """Check int32 extremes, threshold changes, and strict native Boolean results."""
    from bled.ingest.observe import Plan
    from bled.ingest.predicate_cobol_nix import emit

    inputs = [0, 8, 9, 10, MAX_AMOUNT]
    predicate = "predicate"
    for target in targets:
        def execute_plan(operator, limit, data):
            program = emit(Plan(predicate, {"op": operator, "n": limit}), target)
            return execute(target, program, predicate, data)

        if execute_plan(">", 9, inputs) != [False, False, False, True, True]:
            raise ValueError(f"{target}: wrong strict predicate")
        if execute_plan(">=", MAX_AMOUNT, [0, MAX_AMOUNT - 1, MAX_AMOUNT]) != [False, False, True]:
            raise ValueError(f"{target}: wrong int32 boundary predicate")
        for operator, threshold in ((">=", 9), (">", 8)):
            if execute_plan(operator, threshold, inputs) != [False, False, True, True, True]:
                raise ValueError(f"{target}: predicate fault escaped detection")
        source = emit(Plan(predicate, {"op": ">", "n": 9}), target)
        _invalid_native_input(target, source)
        mutant = source.replace('display "1"', 'display "01"') if target == "cobol" else "amount: 1"
        try:
            execute(target, mutant, predicate, [10])
        except ReferenceError:
            continue
        raise ValueError(f"{target}: wrong Boolean output escaped detection")
