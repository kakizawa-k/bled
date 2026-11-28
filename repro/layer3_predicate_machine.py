"""Execute exported predicate machine code with the existing LLVM/Unicorn driver."""
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from layer2_reference import MissingReference, version
from layer3_embedded import target_run
from bled.ingest.observe import Plan
from bled.ingest.predicate_machine import TARGETS, emit
from bled.measure.memcap import guard_input


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    """Identify the assembler and emulator used for the target."""
    with TemporaryDirectory() as directory:
        return version(target, Path(directory))


def run(target, source, inputs):
    """Assemble and execute the block once per amount in the input register."""
    guard_input(source, 4096, "predicate assembly")
    if len(inputs) > 4096 or any(type(value) is not int or not 0 <= value < 2**31 for value in inputs):
        raise ValueError("expected at most 4096 nonnegative int32 inputs")
    try:
        values = target_run(target, "predicate", source, inputs)
    except ImportError as exc:
        raise MissingReference("unicorn") from exc
    if len(values) != len(inputs) or any(type(value) is not int or value not in (0, 1) for value in values):
        raise ValueError(f"{target}: the whole result register must hold 0 or 1")
    return [bool(value) for value in values]


def controls():
    """Check immediate-encoding boundaries and reject wrong comparisons and results."""
    maximum = 2**31 - 1
    thresholds = (0, 7, 2047, 2048, 65535, 65536, maximum - 1, maximum)
    corrupt = {"x86": "xor eax, 256\n", "arm": "orr x0, x0, #0x100000000\n",
               "riscv": "ori a0, a0, 256\n"}
    for target in sorted(TARGETS):
        for n in thresholds:
            inputs = sorted({0, maximum, n, max(0, n - 1), min(maximum, n + 1)})
            for op in (">", ">="):
                plan = Plan("predicate", {"op": op, "n": n})
                source = emit(plan, target)
                expected = [n < value or (op == ">=" and n == value) for value in inputs]
                if run(target, source, inputs) != expected:
                    raise ValueError(f"{target}: incorrect {op} {n} output near the boundary")
        strict = emit(Plan("predicate", {"op": ">", "n": 7}), target)
        inclusive = emit(Plan("predicate", {"op": ">=", "n": 7}), target)
        if run(target, inclusive, [6, 7, 8]) == run(target, strict, [6, 7, 8]):
            raise ValueError(f"{target}: the comparison mutation escaped detection")
        try:
            run(target, strict + corrupt[target], [6, 7, 8])
        except ValueError as exc:
            if "whole result register" not in str(exc):
                raise
        else:
            raise ValueError(f"{target}: a corrupted Boolean escaped detection")
