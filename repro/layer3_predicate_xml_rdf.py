"""Run generated scalar predicates in BaseX and RDFLib."""

from functools import lru_cache
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from layer2_reference import MissingReference, ReferenceError, call, version

from bled.measure.memcap import guard_input


TARGETS = ("xquery", "sparql")
MAX_AMOUNT = 2**31 - 1


def _basex_path():
    executable = shutil.which("basex")
    if executable is None:
        raise MissingReference("BaseX")
    return executable


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    """Report the engine version used for the generated source."""
    if target not in TARGETS:
        raise ValueError(f"unknown predicate target: {target}")
    with TemporaryDirectory() as temp:
        if target == "xquery":
            out, _ = call([_basex_path(), "-q", "db:system()/*/version/string()"], Path(temp))
            return "BaseX " + out.strip()
        return version(target, Path(temp))


@lru_cache(maxsize=512)
def _basex(source, amount):
    # Many source languages produce identical queries. Only cache measurements
    # of the same emitted bytes and the same external binding in this run.
    with TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "predicate.xq").write_bytes(source.encode("utf-8"))
        out, _ = call([_basex_path(), "-smethod=json", f"-bamount={amount}", "predicate.xq"], path)
    lines = out.splitlines()
    if len(lines) != 1 or lines[0] not in ("true", "false"):
        raise ReferenceError(f"expected one BaseX boolean, got {lines!r}")
    return lines[0] == "true"


def _sparql(source, inputs):
    try:
        from rdflib import Graph, Literal
        from rdflib.plugins.sparql import prepareQuery
    except ImportError as exc:
        raise MissingReference("rdflib") from exc

    graph = Graph()
    query = prepareQuery(source)
    results = []
    for amount in inputs:
        observed = graph.query(query, initBindings={"amount": Literal(amount)})
        if observed.type != "ASK" or type(observed.askAnswer) is not bool:
            raise ReferenceError("expected one SPARQL ASK boolean")
        results.append(observed.askAnswer)
    return results


def run(target, source, inputs):
    """Evaluate one boolean per input using the target runtime."""
    guard_input(source, 4096, "predicate source")
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 128 nonnegative int32 amounts")
    if target == "xquery":
        return [_basex(source, amount) for amount in inputs]
    if target == "sparql":
        return _sparql(source, inputs)
    raise ValueError(f"unknown predicate target: {target}")


def controls():
    """Exercise a third threshold, a strict comparison, and invalid output."""
    from bled.ingest import read
    from bled.ingest.observe import lower
    from bled.ingest.predicate_xml_rdf import emit

    plan = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts = [0, 8, 9, 10, MAX_AMOUNT]
    expected = [False, False, False, True, True]
    if [plan.execute(amount) for amount in amounts] != expected:
        raise ValueError("Bled lost the strict comparison or the third threshold")

    non_booleans = {
        "xquery": "declare variable $amount as xs:integer external;\nstring($amount = 0)",
        "sparql": "SELECT ?amount WHERE {}",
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
