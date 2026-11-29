"""Measure original database, spreadsheet, and XSLT amount eligibility rules."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import native_comparison_inputs as comparison, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, version
from layer3_evidence import digest, input_digest
import layer3_predicate_database as database
import layer3_predicate_dax as dax
import layer3_predicate_windows as windows


TARGETS = comparison.TARGETS
KIND = comparison.KIND
MAX_AMOUNT = comparison.MAX_AMOUNT
_PG_DECLARATION = (
    "CREATE FUNCTION pg_temp.bled_predicate(amount integer) RETURNS boolean\n"
    "LANGUAGE plpgsql AS $bled$\n"
)


def examples():
    inputs, expected = vectors(KIND)
    return [dict(language=language, kind=KIND, inputs=inputs, expected=expected,
                 sources=[comparison.source(language, threshold) for threshold in (7, 8)])
            for language in TARGETS]


def _xslt(source, inputs):
    try:
        from lxml import etree
    except ImportError as exc:
        raise MissingReference("lxml with libxslt") from exc

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    sheet = etree.fromstring(source.encode("utf-8"), parser)
    transform = etree.XSLT(sheet, access_control=etree.XSLTAccessControl.DENY_ALL)
    doc = etree.fromstring(b"<order/>", parser)
    output = []
    for amount in inputs:
        # libxslt receives a validated decimal as the external XPath number.
        observed = bytes(transform(doc, amount=str(amount)))
        if observed not in (b"true", b"false"):
            raise ReferenceError("XSLT: expected exactly one serialized XPath Boolean")
        output.append(observed == b"true")
    return output


def native(language, source, inputs):
    """Bind the same integers and observe one native Boolean per input."""
    guard_input(source, 4096, "native predicate source")
    if len(inputs) > 128 or any(type(amount) is not int or not 0 <= amount <= MAX_AMOUNT
                               for amount in inputs):
        raise ValueError("expected at most 128 nonnegative int32 amounts")
    if language in database.TARGETS:
        if language == "plsql":
            source += "/\n"  # SQL*Plus execution delimiter
        elif language == "plpgsql":
            source = _PG_DECLARATION + source + "$bled$;\n"
        return database.run(language, source, inputs)
    if language in windows.TARGETS:
        return windows.run(language, source, inputs)
    if language == "dax":
        return dax.execute(language, source, KIND, inputs)
    if language == "xslt":
        return _xslt(source, inputs)
    raise ValueError(f"unknown predicate source {language}")


def runtime(language):
    if language in database.TARGETS:
        return database.runtime(language)
    if language in windows.TARGETS:
        return windows.runtime(language)
    if language == "dax":
        return dax.runtime(language)
    if language == "xslt":
        with TemporaryDirectory() as temp:
            return version(language, Path(temp))
    raise ValueError(f"unknown predicate source {language}")


def _strict(language, source):
    return source.replace("&gt;= 9", "&gt; 9") if language == "xslt" else source.replace(">= 9", "> 9")


def controls(language):
    inputs = [0, 8, 9, 10, MAX_AMOUNT - 1, MAX_AMOUNT, 9]
    for threshold, expected in (
        (0, [True] * 7),
        (9, [False, False, True, True, True, True, True]),
        (MAX_AMOUNT, [False, False, False, False, False, True, False]),
    ):
        source = comparison.source(language, threshold)
        plan = lower(read(language, source))
        if plan != Plan(KIND, {"op": ">=", "n": threshold}) or not same(
            [plan.execute(amount) for amount in inputs], expected
        ) or not same(native(language, source, inputs), expected):
            raise ValueError(f"{language}: incorrect amount eligibility boundary")

    authored = comparison.source(language, 9)
    strict = _strict(language, authored)
    if not same(native(language, strict, inputs), [False, False, False, True, True, True, False]):
        raise ValueError(f"{language}: strict-comparison fault escaped detection")
    altered_threshold = authored.replace("= 9", f"= {MAX_AMOUNT + 1}")
    for unrelated in (strict, altered_threshold):
        try:
            lower(read(language, unrelated))
        except ValueError:
            continue
        raise ValueError(f"{language}: importer accepted a rule outside the documented profile")

    old, new = {
        "plsql": (":matched := 1", ":matched := 2"),
        "plpgsql": ("(amount >= 9)", "NULL"),
        "tsql": (" AS bit)", " AS int)"),
        "cypher": ("($amount >= 9)", "1"),
        "powerquery": ("as logical => (amount >= 9)", "as number => 1"),
        "dax": ("IF('PredicateInputs'[Amount] >= 9, TRUE(), FALSE())", "1"),
        "xslt": ("number($amount) &gt;= 9", "number($amount)"),
    }[language]
    if old not in authored:
        raise ValueError(f"{language}: could not insert observation fault")
    try:
        native(language, authored.replace(old, new), [9])
    except ReferenceError:
        return
    raise ValueError(f"{language}: accepted wrong native result type or projection")


def measure(targets=TARGETS):
    receipts = []
    for sample in examples():
        language = sample["language"]
        if language not in targets:
            continue
        identity = runtime(language)
        sources, inputs, expected = sample["sources"], sample["inputs"], sample["expected"]
        units = [read(language, source) for source in sources]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"op": ">=", "n": threshold}) for threshold in (7, 8)]:
            raise ValueError(f"{language}: lost one original threshold")
        bled = [[plan.execute(amount) for amount in inputs] for plan in plans]
        observed = [native(language, source, inputs) for source in sources]
        if not same(bled, expected) or not same(observed, expected) or same(*observed):
            raise ValueError(f"{language}: original engine, Bled, and fixed vectors disagree")
        controls(language)
        receipts.append(dict(language=language, kind=KIND, source_runtime=identity,
                             source_sha256=list(map(digest, sources)), unit_sha256=list(map(input_digest, units)),
                             inputs_sha256=input_digest(inputs), source_values=observed))
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} original native amount eligibility rules matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 240, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
