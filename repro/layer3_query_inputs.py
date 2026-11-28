"""Measure SQLite, Neo4j, and RDFLib subtraction with external integer bindings."""

import argparse
from contextlib import closing
from itertools import islice
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from bled.ingest import query_inputs, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_extended import _neo4j
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, version
from layer3_evidence import digest, input_digest
from layer3_predicate_database import _require_service


TARGETS = query_inputs.TARGETS
KIND = "subtract"
MAX_AMOUNT = 2**30


def examples():
    """Describe two authored variants of each source and their fixed observations."""
    inputs, expected = vectors(KIND)
    return [dict(language=lang, kind=KIND, sources=[query_inputs.source(lang, n) for n in (7, 8)],
                 inputs=inputs, expected=expected) for lang in TARGETS]


def _sqlite(source, inputs):
    result = []
    with closing(sqlite3.connect(":memory:")) as connection:
        for amount in inputs:
            cursor = connection.execute(source, {"amount": amount})
            rows = cursor.fetchmany(2)
            if (cursor.description is None or len(cursor.description) != 1 or cursor.description[0][0] != "net"
                    or len(rows) != 1 or type(rows[0][0]) is not int):
                raise ReferenceError("SQLite expected one integer result in column net")
            result.append(rows[0][0])
    return result


def _cypher(source, inputs):
    _require_service("cypher")
    try:
        from neo4j import READ_ACCESS
    except ImportError as exc:
        raise MissingReference("Neo4j Python driver") from exc

    values = []
    with _neo4j() as driver, driver.session(default_access_mode=READ_ACCESS) as session:
        with session.begin_transaction(timeout=10) as tx:
            for amount in inputs:
                result = tx.run(source, amount=amount)
                rows = result.fetch(2)
                if result.keys() != ["net"] or len(rows) != 1 or type(rows[0]["net"]) is not int:
                    raise ReferenceError("Neo4j expected one integer result in column net")
                values.append(rows[0]["net"])
            tx.rollback()
    return values


def _sparql(source, inputs):
    try:
        from rdflib import Graph, Literal, Variable, XSD
        from rdflib.plugins.sparql import prepareQuery
    except ImportError as exc:
        raise MissingReference("RDFLib") from exc

    graph, query = Graph(), prepareQuery(source)
    result = []
    for amount in inputs:
        answer = graph.query(query, initBindings={"amount": Literal(amount, datatype=XSD.integer)})
        if answer.type != "SELECT" or answer.vars != [Variable("net")]:
            raise ReferenceError("RDFLib expected one selected variable net")
        rows = list(islice(answer, 2))
        term = rows[0][0] if len(rows) == 1 else None
        if not isinstance(term, Literal) or term.datatype != XSD.integer or type(term.toPython()) is not int:
            raise ReferenceError("RDFLib expected exactly one xsd:integer result")
        result.append(term.toPython())
    return result


def native(language, source, inputs):
    """Execute the authored bytes using a real native query engine."""
    guard_input(source, 4096, "native query source")
    if len(inputs) > 128 or any(type(x) is not int or not -MAX_AMOUNT <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 128 bounded signed integer inputs")
    drivers = {"sql": _sqlite, "cypher": _cypher, "sparql": _sparql}
    if language not in drivers:
        raise ValueError(f"unknown native query engine {language}")
    return drivers[language](source, inputs)


def controls(targets=TARGETS):
    """Check the varying literal, native signed limits, and refusal of adjacent query shapes."""
    cap, maximum = MAX_AMOUNT, query_inputs.MAX_DEDUCTION
    inputs = [-cap, -1, 0, 8, 9, 10, cap]
    invalid_results = {
        "sql": ("SELECT CAST(@amount AS REAL) AS net;", "SELECT @amount - 9 AS net UNION ALL SELECT 0;"),
        "cypher": ("RETURN toFloat($amount) AS net", "UNWIND [1, 2] AS item RETURN $amount - 9 AS net"),
        "sparql": ("SELECT (STR(?amount) AS ?net) WHERE { }",
                   "SELECT (?amount - 9 AS ?net) WHERE { VALUES ?item { 1 2 } }"),
    }
    for language in targets:
        for deduction, expected in ((0, inputs), (9, [-cap - 9, -10, -9, -1, 0, 1, cap - 9]),
                                    (maximum, [-cap - maximum, -1 - maximum, -maximum, 8 - maximum,
                                               9 - maximum, 10 - maximum, cap - maximum])):
            source = query_inputs.source(language, deduction)
            plan = lower(read(language, source))
            if plan != Plan(KIND, {"n": deduction}) or not same([plan.execute(x) for x in inputs], expected):
                raise ValueError(f"{language}: lost the changed deduction or signed bounds in Bled")
            if not same(native(language, source, inputs), expected):
                raise ValueError(f"{language}: native deduction or signed bounds disagree")

        original = query_inputs.source(language, 9)
        addition = original.replace(" - 9", " + 9")
        if not same(native(language, addition, [-1, 0, 8]), [8, 9, 17]):
            raise ValueError(f"{language}: addition control did not change the observation")
        for mutated in (addition, original.replace("amount", "other"), original.replace(" net", " opposite")
                        if language != "sparql" else original.replace("?net", "?opposite"),
                        original.replace(" - 9", " - -9"), original.replace(" - 9", f" - {maximum + 1}")):
            try:
                lower(read(language, mutated))
            except ValueError:
                continue
            raise ValueError(f"{language}: importer accepted a changed query or binding")
        for invalid in invalid_results[language]:
            try:
                native(language, invalid, [9])
            except ReferenceError:
                continue
            raise ValueError(f"{language}: invalid native column type or row count passed validation")


def measure(targets=TARGETS):
    """Collect source-only receipts for the generic alternate-source verifier."""
    records = []
    for example in examples():
        language = example["language"]
        if language not in targets:
            continue
        codes, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, code) for code in codes]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"n": 7}), Plan(KIND, {"n": 8})]:
            raise ValueError(f"{language}: did not retain both query constants")
        outputs = [native(language, code, inputs) for code in codes]
        bled_values = [[plan.execute(x) for x in inputs] for plan in plans]
        if not same(outputs, expected) or not same(bled_values, expected) or same(outputs[0], outputs[1]):
            raise ValueError(f"{language}: independent source, Bled or fixed vectors disagree")
        with TemporaryDirectory() as temp:
            engine = version(language, Path(temp))
        records.append(dict(language=language, kind=KIND, source_runtime=engine,
                            source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=outputs))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native query sources matched")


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
