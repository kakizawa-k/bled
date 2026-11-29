"""Run generated integer predicates under Bash, CMake and LaTeX."""
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import Plan, lower
from bled.ingest.predicate_build import MAX_AMOUNT, TARGETS, emit
from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target not in TARGETS:
        raise ValueError(f"unknown predicate target: {target}")
    with TemporaryDirectory() as temp:
        output, _ = call([target, "--version"], Path(temp))
    return output.splitlines()[0]


@lru_cache(maxsize=512)
def _observe(target, source, amount):
    with TemporaryDirectory() as temp:
        path = Path(temp)
        if target == "bash":
            (path / "predicate.sh").write_bytes(source.encode("utf-8"))
            command = ["bash", "--noprofile", "--norc", "predicate.sh", amount]
            prefix = None
        elif target == "cmake":
            (path / "predicate.cmake").write_bytes(source.encode("utf-8"))
            command = ["cmake", f"-Damount={amount}", "-P", "predicate.cmake"]
            prefix = "-- BLED_BOOLEAN="
        else:
            (path / "predicate.tex").write_bytes(source.encode("utf-8"))
            (path / "amount.tex").write_bytes(f"\\def\\BledAmount{{{amount}}}\n".encode("ascii"))
            command = ["latex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "predicate.tex"]
            prefix = "BLED_BOOLEAN="
        output, _ = call(command, path)
    lines = output.splitlines()
    found = lines if prefix is None else [line[len(prefix):] for line in lines if line.startswith(prefix)]
    if len(found) != 1 or found[0] not in ("true", "false"):
        raise ReferenceError(f"{target}: expected one boolean, got {found!r}")
    return found[0] == "true"


def run(target, source, inputs):
    """Evaluate the generated program once per decimal int32 input."""
    if target not in TARGETS:
        raise ValueError(f"unknown predicate target: {target}")
    guard_input(source, 4096, "predicate source")
    if len(inputs) > 128 or any(type(value) is not int or not 0 <= value <= MAX_AMOUNT for value in inputs):
        raise ValueError("expected at most 128 nonnegative int32 amounts")
    return [_observe(target, source, str(amount)) for amount in inputs]


def controls():
    """Challenge comparison strictness, decimal input and boolean observations."""
    unit = ingest.read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }")
    amounts, expected = [0, 8, 9, 10, MAX_AMOUNT], [False, False, False, True, True]
    if [lower(unit).execute(amount) for amount in amounts] != expected:
        raise ValueError("Bled lost the comparison or threshold")
    inclusive_mutations = {
        "bash": ("amount > 9", "amount >= 9"),
        "cmake": ("amount GREATER 9", "amount GREATER_EQUAL 9"),
        "latex": ("\\BledValue>9\\relax", "\\BledValue>8\\relax"),
    }
    for target, (before, after) in inclusive_mutations.items():
        generated = export_unit(unit, target)
        if run(target, generated, amounts) != expected:
            raise ValueError(f"{target}: strict comparison disagrees with Bled")
        mutated = generated.replace(before, after)
        if mutated == generated or run(target, mutated, amounts) != [False, False, True, True, True]:
            raise ValueError(f"{target}: inclusive mutation was not detected")

        for op, want in ((">=", [False, True]), (">", [False, False])):
            upper = emit(Plan("predicate", {"op": op, "n": MAX_AMOUNT}), target)
            if run(target, upper, [MAX_AMOUNT - 1, MAX_AMOUNT]) != want:
                raise ValueError(f"{target}: comparison overflowed at the maximum input")
        if _observe(target, generated, "0000000010") is not True:
            raise ValueError(f"{target}: input with leading zeroes was not decimal")

        try:
            run(target, generated.replace("true", "unexpected"), [10])
        except ReferenceError:
            continue
        raise ValueError(f"{target}: malformed boolean escaped detection")
