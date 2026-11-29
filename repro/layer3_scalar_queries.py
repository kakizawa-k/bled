"""Observe generated scalar queries in SQLite, libxml2 XPath, and GNU AWK."""

from contextlib import closing
import math
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call
from layer3_predicate_queries import _xpath_engine, runtime


TARGETS = ("sql", "xpath", "awk")
INT_RANGES = {
    "subtract": (-2**30, 2**30), "counter": (-2**30, 2**30), "fee": (0, 2**31 - 1),
    "bounded-predicate": (-16, 15), "invocations": (0, 256),
}
REAL = ("current", "derivative")
SQL_KINDS = ("fee", "bounded-predicate", "invocations")
INTEGER_TEXT = re.compile(r"-?(?:0|[1-9][0-9]*)")
NUMBER_TEXT = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


def _sqlite(source, inputs):
    with closing(sqlite3.connect(":memory:")) as connection:
        results = []
        for x in inputs:
            rows = connection.execute(source, {"x": x}).fetchmany(2)
            if len(rows) != 1 or len(rows[0]) != 1:
                raise ReferenceError("expected one SQLite scalar result")
            results.append(rows[0][0])
        return results


def _xpath(source, inputs):
    engine = _xpath_engine()
    expression = engine.XPath(source)
    context = engine.Element("context")
    return [expression(context, x=x) for x in inputs]


def _awk(source, inputs):
    with TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "scalar.awk").write_bytes(source.encode("utf-8"))
        wire = "".join(f"{x}\n" for x in inputs)
        guard_input(wire, 131072, "AWK scalar inputs")
        out, _ = call(["gawk", "-f", "scalar.awk"], path, wire)
    values = out.splitlines()
    if len(values) != len(inputs):
        raise ReferenceError("expected one AWK record per input")
    return values


def _booleans(dest, results):
    if dest == "sql" and all(type(value) is int and value in (0, 1) for value in results):
        return [value == 1 for value in results]
    if dest == "xpath" and all(type(value) is bool for value in results):
        return results
    if dest == "awk" and all(value in ("true", "false") for value in results):
        return [value == "true" for value in results]
    raise ReferenceError(f"{dest}: expected scalar Boolean results")


def _numbers(dest, results, real):
    if dest == "awk":
        syntax = NUMBER_TEXT if real else INTEGER_TEXT
        if any(len(value) > 32 or not syntax.fullmatch(value) for value in results):
            raise ReferenceError("AWK: invalid numeric result")
        results = [float(value) if real else int(value) for value in results]
    else:
        dtype = float if dest == "xpath" else int
        if any(type(value) is not dtype for value in results):
            raise ReferenceError(f"{dest}: wrong numeric result type")
    limit = 2**62 if real else 2**32
    if any(abs(value) > limit or not math.isfinite(value) for value in results):
        raise ReferenceError(f"{dest}: out-of-range numeric result")
    if not real and any(value != int(value) for value in results):
        raise ReferenceError(f"{dest}: expected exact integer results")
    return [int(value) if value == int(value) else value for value in results]


def execute(dest, source, kind, inputs):
    """Check typed results from the actual target with bounded scalar inputs."""
    drivers = {"sql": _sqlite, "xpath": _xpath, "awk": _awk}
    if dest not in drivers or (dest == "sql" and kind not in SQL_KINDS):
        raise ValueError(f"{dest}: unsupported scalar query profile {kind}")
    guard_input(source, 4096, "scalar query")
    if len(inputs) > 4096:
        raise ValueError("expected at most 4096 scalar inputs")
    real = kind in REAL
    if real:
        valid = all(type(x) in (int, float) and abs(x) <= 2**31 for x in inputs)
    else:
        lo, hi = INT_RANGES[kind]
        valid = all(type(x) is int and lo <= x <= hi for x in inputs)
    if not valid:
        raise ValueError(f"expected in-range {kind} inputs")
    results = drivers[dest](source, inputs)
    return _booleans(dest, results) if kind == "bounded-predicate" else _numbers(dest, results, real)


def controls(targets=TARGETS):
    """Check exact integers and fractions, boundary comparisons, and incorrect result types."""
    from bled.ingest.observe import Plan
    from bled.ingest.scalar_queries import emit
    from layer2 import same

    cap, maximum = 2**30, 2**31 - 1
    fee_args = {"n": 9, "op": ">", "yes": 2, "no": 600}
    fee_inputs = [0, 8, 9, 10, maximum]
    cases = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [-cap - maximum, -maximum, cap - maximum]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [maximum - cap, maximum, maximum + cap]),
        ("fee", fee_args, fee_inputs, [600, 600, 600, 2, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 600, "no": 2}, fee_inputs, [2, 2, 600, 600, 600]),
        ("bounded-predicate", {"n": -16, "op": ">"}, [-16, -15, 0, 15], [False, True, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
        ("current", {"n": 9}, [-0.5, 0.125, 0, 0.5, 2**31], [-4.5, 1.125, 0, 4.5, 9 * 2**31]),
        ("derivative", {"n": 9}, [-0.125, 0.5, 1, 2], [-1.125, 4.5, 9, 18]),
    )
    wrong_types = {
        "sql": "SELECT 1.0;",
        "xpath": "1",
        "awk": '{ print "1" }',
    }
    wrong_numbers = {
        "sql": "SELECT 1.5;",
        "xpath": "1.5",
        "awk": '{ print "1.5" }',
    }
    for dest in targets:
        for kind, args, inputs, expected in cases:
            if dest == "sql" and kind not in SQL_KINDS:
                if emit(Plan(kind, args), dest) is not None:
                    raise ValueError(f"{dest}: this writer would replace the existing {kind} route")
                continue
            result = execute(dest, emit(Plan(kind, args), dest), kind, inputs)
            if not same(result, expected):
                raise ValueError(f"{dest}: incorrect {kind} boundary observations")
        changed = emit(Plan("fee", {**fee_args, "op": ">="}), dest)
        if execute(dest, changed, "fee", fee_inputs) != [600, 600, 2, 2, 2]:
            raise ValueError(f"{dest}: changed comparison escaped detection")
        if dest != "sql":
            changed = emit(Plan("current", {"n": 8}), dest)
            if execute(dest, changed, "current", [-0.5, 0.125]) != [-4, 1]:
                raise ValueError(f"{dest}: changed coefficient escaped detection")
        for invalid, kind in ((wrong_types[dest], "bounded-predicate"), (wrong_numbers[dest], "fee")):
            try:
                execute(dest, invalid, kind, [1])
            except ReferenceError:
                continue
            raise ValueError(f"{dest}: incorrect {kind} type passed the check")
