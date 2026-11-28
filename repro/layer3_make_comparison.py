"""Read the resolved GNU Make variable after evaluating a standalone build configuration."""
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.make_comparison import KINDS, MAX_AMOUNT, emit
from bled.ingest.observe import Plan
from layer2_reference import ReferenceError
from layer3_make_variable import _make, runtime


def _observe(text, kind, inputs):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "settings.mk").write_bytes(text.encode())
        (work / "probe.mk").write_bytes(b"include settings.mk\n$(info RESULT=[$(result)])\n.PHONY: probe\nprobe:\n")
        results = []
        for x in inputs:
            lines = _make(["-rRs", "--no-print-directory", "-f", "probe.mk", "probe", "amount=" + x], work).splitlines()
            if len(lines) != 1 or not lines[0].startswith("RESULT=[") or not lines[0].endswith("]"):
                raise ReferenceError("expected one Make result")
            raw = lines[0][8:-1]
            if kind == "predicate" and raw in ("true", "false"):
                results.append(raw == "true")
            elif kind == "fee" and raw.isascii() and raw.isdecimal():
                results.append(int(raw))
            elif kind == "echo-if" and raw in ("", "free"):
                results.append([raw] if raw else [])
            else:
                raise ReferenceError(f"unexpected Make {kind} result {raw!r}")
        return results


def execute(target, source, kind, inputs):
    if target != "make" or kind not in KINDS:
        raise ValueError((target, kind))
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected bounded nonnegative int32 amounts")
    return _observe(source, kind, list(map(str, inputs)))


def controls():
    for n in (0, 10, 99, 1234, MAX_AMOUNT):
        inputs = sorted({0, max(0, n-1), n, min(MAX_AMOUNT, n+1), MAX_AMOUNT})
        for op in (">", ">="):
            program = emit(Plan("predicate", {"op": op, "n": n}), "make")
            if _observe(program, "predicate", [f"{x:010d}" for x in inputs]) != [
                x > n if op == ">" else x >= n for x in inputs
            ]:
                raise ValueError("lost ordering or equality at a decimal boundary")
    for bad in ("-1", "", "1 2", "X7", "2147483648", "00000000001"):
        try:
            _observe(program, "predicate", [bad])
        except ReferenceError:
            continue
        raise ValueError(f"accepted an invalid amount {bad!r}")
    fee = emit(Plan("fee", {"op": ">", "n": 10, "yes": 8, "no": 2}), "make")
    if execute("make", fee, "fee", [9, 10, 11]) != [2, 2, 8]:
        raise ValueError("Make lost a fee operand")
