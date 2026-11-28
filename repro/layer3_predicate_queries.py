"""Drive generated scalar queries with their native engines."""

from contextlib import closing
from functools import lru_cache
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from layer2_reference import MissingReference, ReferenceError, call, version

from bled.measure.memcap import guard_input


TARGETS = ("sql", "xpath", "awk")
MAX_AMOUNT = 2**31 - 1


def _xpath_engine():
    try:
        from lxml import etree
    except ImportError as exc:
        raise MissingReference("lxml") from exc
    return etree


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    """Report the engine version used for a generated program."""
    if target == "sql":
        return "SQLite " + sqlite3.sqlite_version
    if target == "xpath":
        return "libxml2 " + ".".join(map(str, _xpath_engine().LIBXML_VERSION))
    if target == "awk":
        with TemporaryDirectory() as temp:
            return version(target, Path(temp))
    raise ValueError(f"unknown predicate target: {target}")


def run(target, source, inputs):
    """Evaluate one boolean per amount using the generated source directly."""
    guard_input(source, 4096, "predicate source")
    if len(inputs) > 4096 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 4096 nonnegative int32 amounts")

    if target == "sql":
        with closing(sqlite3.connect(":memory:")) as connection:
            results = []
            for amount in inputs:
                rows = connection.execute(source, {"amount": amount}).fetchmany(2)
                if len(rows) != 1 or len(rows[0]) != 1 or type(rows[0][0]) is not int or rows[0][0] not in (0, 1):
                    raise ReferenceError(f"expected one SQLite boolean, got {rows!r}")
                results.append(rows[0][0] == 1)
            return results

    if target == "xpath":
        engine = _xpath_engine()
        expression = engine.XPath(source)
        context = engine.Element("context")
        results = [expression(context, amount=amount) for amount in inputs]
        if any(type(value) is not bool for value in results):
            raise ReferenceError(f"expected XPath booleans, got {results!r}")
        return results

    if target == "awk":
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "predicate.awk").write_bytes(source.encode("utf-8"))
            stdin = "".join(f"{amount}\n" for amount in inputs)
            guard_input(stdin, 45_056, "AWK stdin")
            out, _ = call(["gawk", "-f", "predicate.awk"], path, stdin)
        results = out.splitlines()
        if len(results) != len(inputs) or any(value not in ("0", "1") for value in results):
            raise ReferenceError(f"expected {len(inputs)} AWK boolean records, got {results!r}")
        return [value == "1" for value in results]

    raise ValueError(f"unknown predicate target: {target}")


def controls():
    """Challenge the generated comparison and the adapters' boolean checks."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_queries import emit

    plan = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts = [0, 8, 9, 10, MAX_AMOUNT]
    expected = [False, False, False, True, True]
    if [plan.execute(amount) for amount in amounts] != expected:
        raise ValueError("Bled lost the strict comparison or the third threshold")

    non_booleans = {
        "sql": "SELECT :amount * 0.0 + 1.0;",
        "xpath": "number($amount)",
        "awk": "{ print \"true\" }",
    }
    for target in TARGETS:
        source = emit(plan, target)
        if run(target, source, amounts) != expected:
            raise ValueError(f"{target}: strict comparison or third threshold was lost")
        mutated = source.replace(" > ", " >= ")
        if run(target, mutated, amounts) != [False, False, True, True, True]:
            raise ValueError(f"{target}: strict-to-inclusive fault escaped detection")
        try:
            run(target, non_booleans[target], amounts)
        except ReferenceError:
            continue
        raise ValueError(f"{target}: invalid boolean escaped detection")
