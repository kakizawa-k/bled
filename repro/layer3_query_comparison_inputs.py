"""Measure original SQLite, RDFLib, libxml2, and BaseX eligibility queries."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import query_comparison_inputs, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_evidence import digest, input_digest
from layer3_predicate_queries import run as sql_xpath, runtime as sql_xpath_runtime
from layer3_predicate_xml_rdf import run as xml_rdf, runtime as xml_rdf_runtime


TARGETS = query_comparison_inputs.TARGETS
KIND = "predicate"


def examples():
    """Describe the original queries using the established shared input fixtures."""
    inputs, expected = vectors(KIND)
    return [dict(language=language, kind=KIND, inputs=inputs, expected=expected,
                 sources=[query_comparison_inputs.source(language, n) for n in (7, 8)])
            for language in TARGETS]


def native(language, source, inputs):
    """Evaluate a real native Boolean, or SQLite's exact int 0/1 projection."""
    run = sql_xpath if language in ("sql", "xpath") else xml_rdf
    return run(language, source, inputs)


def _runtime(language):
    return sql_xpath_runtime(language) if language in ("sql", "xpath") else xml_rdf_runtime(language)


def controls(targets=TARGETS):
    """Check changed thresholds, native result types, and rejection of other query shapes."""
    maximum = query_comparison_inputs.MAX_THRESHOLD
    inputs = [0, 8, 9, 10, maximum - 1, maximum]
    wrong_results = {
        "sql": "SELECT (@amount * 0.0) + 1.0 AS eligible;",
        "sparql": "SELECT ?amount WHERE { }",
        "xpath": "number($amount)",
        "xquery": 'declare variable $amount as xs:integer external; string($amount >= 9)',
    }
    for language in targets:
        for threshold, expected in (
            (0, [True] * 6),
            (9, [False, False, True, True, True, True]),
            (maximum, [False, False, False, False, False, True]),
        ):
            code = query_comparison_inputs.source(language, threshold)
            plan = lower(read(language, code))
            if plan != Plan(KIND, {"op": ">=", "n": threshold}) or not same(
                [plan.execute(x) for x in inputs], expected
            ):
                raise ValueError(f"{language}: lost the native amount threshold")
            if not same(native(language, code, inputs), expected):
                raise ValueError(f"{language}: native Boolean differs at the boundary")

        code = query_comparison_inputs.source(language, 9)
        strict = code.replace(" >= 9", " > 9")
        if native(language, strict, inputs) != [False, False, False, True, True, True]:
            raise ValueError(f"{language}: native strict comparison did not change the result")
        for alternate in (strict, code.replace("amount", "gross"), code.replace(" >= 9", " >= -9"),
                          code.replace(" >= 9", f" >= {maximum + 1}")):
            try:
                lower(read(language, alternate))
            except ValueError:
                continue
            raise ValueError(f"{language}: an unrelated binding or comparison passed lowering")

        malformed = [wrong_results[language]]
        if language == "sql":
            malformed.append("SELECT (@amount >= 9) AS eligible UNION ALL SELECT 1;")
        for wrong in malformed:
            try:
                native(language, wrong, [9])
            except ReferenceError:
                continue
            raise ValueError(f"{language}: accepted the wrong native observation type or count")


def measure(targets=TARGETS):
    """Collect actual source observations without calling a destination writer."""
    receipts = []
    for sample in examples():
        language = sample["language"]
        if language not in targets:
            continue
        sources, inputs, expected = sample["sources"], sample["inputs"], sample["expected"]
        units = [read(language, source) for source in sources]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"op": ">=", "n": n}) for n in (7, 8)]:
            raise ValueError(f"{language}: source lost either threshold")
        bled = [[plan.execute(value) for value in inputs] for plan in plans]
        observed = [native(language, source, inputs) for source in sources]
        if not same(bled, expected) or not same(observed, expected) or same(observed[0], observed[1]):
            raise ValueError(f"{language}: original queries, Bled, and fixed vectors disagree")
        receipts.append(dict(language=language, kind=KIND, source_runtime=_runtime(language),
                             source_sha256=list(map(digest, sources)), unit_sha256=list(map(input_digest, units)),
                             inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native amount eligibility queries matched")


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
