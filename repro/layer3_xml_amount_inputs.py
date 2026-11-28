"""Measure the original invoice sources with libxml2, BaseX and libxslt."""

import argparse
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from bled.ingest import read, xml_amount_inputs
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, call, version
from layer3_evidence import digest, input_digest
from layer3_predicate_xml_rdf import _basex_path, runtime as basex_runtime
from layer3_scalar_compiled import INT_RANGES


def sources(language):
    return [xml_amount_inputs.source(language, n) for n in (7, 8)]


def examples():
    inputs, expected = vectors("subtract")
    return [dict(language=lang, kind="subtract", sources=sources(lang), inputs=inputs, expected=expected)
            for lang in xml_amount_inputs.TARGETS]


@lru_cache(maxsize=len(xml_amount_inputs.TARGETS))
def runtime(language):
    if language == "xquery":
        return basex_runtime(language)
    if language not in xml_amount_inputs.TARGETS:
        raise ValueError(f"unknown invoice source language {language}")
    with TemporaryDirectory() as folder:
        return version(language, Path(folder))


def _invoice(gross):
    return f"<invoice><gross>{gross}</gross><tax>3</tax></invoice>".encode("ascii")


def _xquery(source, inputs):
    with TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "invoice.xq").write_bytes(source.encode("utf-8"))
        observations = []
        for gross in inputs:
            (work / "invoice.xml").write_bytes(_invoice(gross))
            out, _ = call([_basex_path(), "-smethod=json", "-i", "invoice.xml", "invoice.xq"], work)
            try:
                result = json.loads(out)
            except ValueError as exc:
                raise ReferenceError("BaseX: expected a single numeric invoice result") from exc
            if type(result) is not int:
                raise ReferenceError("BaseX: expected a signed integer invoice result")
            observations.append(result)
        return observations


def _libxml(language, source, inputs):
    try:
        from lxml import etree
    except ImportError as exc:
        raise MissingReference("lxml") from exc

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    if language == "xpath":
        query = etree.XPath(source)
        raw = [query(etree.fromstring(_invoice(gross), parser)) for gross in inputs]
        if any(type(result) is not float or not result.is_integer() for result in raw):
            raise ReferenceError("XPath: expected one exact integral numeric value per invoice")
        return [int(result) for result in raw]

    query = etree.XSLT(etree.fromstring(source.encode("utf-8"), parser),
                       access_control=etree.XSLTAccessControl.DENY_ALL)
    output = []
    for gross in inputs:
        observed = str(query(etree.fromstring(_invoice(gross), parser))).strip()
        if not re.fullmatch(r"-?[0-9]{1,16}(?:\.[0-9]{1,16})?(?:[eE][+-]?[0-9]{1,2})?", observed):
            raise ReferenceError("XSLT: expected one signed decimal invoice result")
        value = Decimal(observed)
        if value != value.to_integral_value():
            raise ReferenceError("XSLT: expected an integral invoice result")
        output.append(int(value))
    return output


def native(language, source, inputs):
    """Run a single-gross invoice for every independent bounded scalar input."""
    if language not in xml_amount_inputs.TARGETS:
        raise ValueError(f"unknown invoice source language {language}")
    guard_input(source, 4096, "XML invoice source")
    lo, hi = INT_RANGES["subtract"]
    if len(inputs) > 128 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError("expected at most 128 bounded signed gross values")
    result = _xquery(source, inputs) if language == "xquery" else _libxml(language, source, inputs)
    if any(not -(2**63) <= value < 2**63 for value in result):
        raise ReferenceError(f"{language}: signed invoice result exceeds 64 bits")
    return result


def _refuse(language, source):
    try:
        unit = read(language, source)
    except ValueError:
        return
    try:
        lower(unit)
    except Unsupported:
        return
    raise ValueError(f"{language}: importer accepted a changed invoice operation")


def controls(targets=xml_amount_inputs.TARGETS):
    """Check signed and wide invoices, changed arithmetic and wrong XML paths."""
    cap = 2**30
    maximum = xml_amount_inputs.MAX_DEDUCTION
    for language in targets:
        for n, inputs, expected in ((9, [-1, 0, 8, 9, 10], [-10, -9, -1, 0, 1]),
                                    (maximum, [-cap, 0, cap], [1 - 3 * cap, 1 - 2 * cap, 1 - cap])):
            code = xml_amount_inputs.source(language, n)
            plan = lower(read(language, code))
            if plan != Plan("subtract", {"n": n}) or not same([plan.execute(x) for x in inputs], expected):
                raise ValueError(f"{language}: Bled changed the captured invoice deduction")
            if not same(native(language, code, inputs), expected):
                raise ValueError(f"{language}: native invoice values differ from the oracle")

        baseline = xml_amount_inputs.source(language, 9)
        wrong_field = baseline.replace("/invoice/gross", "/invoice/tax")
        added = baseline.replace(" - 9", " + 9")
        inputs = [-1, 0, 8]
        for mutated, expected in ((wrong_field, [-6, -6, -6]), (added, [8, 9, 17])):
            if mutated == baseline or not same(native(language, mutated, inputs), expected):
                raise ValueError(f"{language}: XML field or arithmetic mutation did not change native results")
            _refuse(language, mutated)
        _refuse(language, baseline.replace(" - 9", " - 2147483648"))


def measure(targets=xml_amount_inputs.TARGETS):
    """Collect independent source receipts for the shared subtract vectors."""
    receipts = []
    for fixture in examples():
        language, kind = fixture["language"], fixture["kind"]
        if language not in targets:
            continue
        codes, inputs, expected = fixture["sources"], fixture["inputs"], fixture["expected"]
        units = [read(language, code) for code in codes]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(kind, {"n": n}) for n in (7, 8)]:
            raise ValueError(f"{language}: both source deductions were not captured")
        bled = [[plan.execute(gross) for gross in inputs] for plan in plans]
        observed = [native(language, code, inputs) for code in codes]
        if not same(bled, expected) or not same(observed, expected) or same(observed[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped-source check disagrees")
        receipts.append(dict(language=language, kind=kind, source_runtime=runtime(language),
                             source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                             inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=xml_amount_inputs.TARGETS, default=xml_amount_inputs.TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native XML invoice sources matched")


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
