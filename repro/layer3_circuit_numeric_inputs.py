"""Measure authored HDL, COBOL, Modelica and LaTeX threshold examples."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import hdl_comparison_inputs as hdl, numeric_comparison_inputs as numeric, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_evidence import digest, input_digest
from layer3_predicate_build import run as build_run, runtime as build_runtime
from layer3_predicate_cobol_nix import execute as cobol_execute, runtime as cobol_runtime
from layer3_predicate_hdl import run as hdl_run, runtime as hdl_runtime
from layer3_scalar_modelica import execute as modelica_execute, runtime as modelica_runtime


TARGETS = hdl.TARGETS + numeric.TARGETS
KIND = "predicate"
MAXIMUM = 2**31 - 1


def source(language, n, op=">="):
    return (hdl if language in hdl.TARGETS else numeric).source(language, n, op)


def examples():
    inputs, expected = vectors(KIND)
    return [dict(language=target, kind=KIND, sources=[source(target, n) for n in (7, 8)],
                 inputs=inputs, expected=expected) for target in TARGETS]


def native(language, text, inputs):
    """Execute the full authored module or program using external inputs."""
    if language in hdl.TARGETS:
        return hdl_run(language, text, inputs)
    if language == "cobol":
        return cobol_execute(language, text, KIND, inputs)
    if language == "modelica":
        guard_input(text, 4096, "Modelica threshold source")
        return modelica_execute(language, text, KIND, inputs)
    return build_run(language, text, inputs)


def runtime(language):
    if language in hdl.TARGETS:
        return hdl_runtime(language)
    if language == "cobol":
        return cobol_runtime(language)
    if language == "modelica":
        return modelica_runtime(language)
    return build_runtime(language)


def _refuse(language, text):
    try:
        unit = read(language, text)
    except ValueError:
        return
    try:
        lower(unit)
    except Unsupported:
        return
    raise ValueError(f"{language}: changed source accepted as executable")


def _mutations(language, text):
    if language == "verilog":
        return (text.replace("amount >= LIMIT", "LIMIT >= amount"),
                text.replace("assign result = eligible;", "assign result = 1'bx;"))
    if language == "systemverilog":
        return (text.replace("amount >= LIMIT", "LIMIT >= amount"),
                text.replace("result = amount >= LIMIT", "result = 1'bz"))
    if language == "vhdl":
        return (text.replace("amount >= cutoff", "cutoff >= amount"),
                text.replace("'1' when amount >= cutoff", "'X' when amount >= cutoff"))
    if language == "cobol":
        return (text.replace("order-amount >= 9", "9 >= order-amount"),
                text.replace('display "1"', 'display "2"'))
    if language == "modelica":
        return (text.replace("amount >= orderLimit", "orderLimit >= amount"),
                text.replace("output Boolean", "output Integer")
                    .replace("amount >= orderLimit", "orderLimit"))
    return (text.replace(r"\BledAmount < 9", r"9 < \BledAmount"),
            text.replace("BLED_BOOLEAN=true", "BLED_BOOLEAN=1"))


def _outside(language, text):
    context = {
        "verilog": ("31'd", ";"),
        "systemverilog": ("31'd", ";"),
        "vhdl": ("to_unsigned(", ","),
        "cobol": (">= ", "\n"),
        "modelica": ("= ", ";"),
        "latex": ("< ", "\\relax"),
    }
    prefix, suffix = context[language]
    return text.replace(f"{prefix}9{suffix}", f"{prefix}{MAXIMUM + 1}{suffix}")


def controls(targets=TARGETS):
    for language in targets:
        probes = [0, 8, 9, 10, 2**30, MAXIMUM]
        for n, op, values, wanted in (
            (9, ">=", probes, [False, False, True, True, True, True]),
            (9, ">", probes, [False, False, False, True, True, True]),
            (MAXIMUM, ">=", [0, MAXIMUM - 1, MAXIMUM], [False, False, True]),
            (MAXIMUM, ">", [0, MAXIMUM - 1, MAXIMUM], [False, False, False]),
        ):
            text = source(language, n, op)
            plan = lower(read(language, text))
            if plan != Plan(KIND, {"n": n, "op": op}) or not same([plan.execute(x) for x in values], wanted):
                raise ValueError(f"{language}: Bled lost the bound or comparator")
            if not same(native(language, text, values), wanted):
                raise ValueError(f"{language}: native source disagreed at a threshold")

        text = source(language, 9)
        flipped, malformed = _mutations(language, text)
        if flipped == text or malformed == text:
            raise ValueError(f"{language}: could not plant a native mutation")
        _refuse(language, flipped)
        _refuse(language, malformed)
        outside = _outside(language, text)
        if outside == text:
            raise ValueError(f"{language}: could not plant a threshold outside the domain")
        _refuse(language, outside)
        # Check that a reversed comparison runs and gives a visibly different answer.
        if not same(native(language, flipped, [8, 9, 10]), [True, True, False]):
            raise ValueError(f"{language}: independent reversed comparison did not change the output")
        message = {
            "cobol": "expected exactly one 0/1 result line",
            "modelica": "expected a Modelica Boolean",
            "latex": "expected one boolean",
        }.get(language, "expected only defined Boolean bits")
        try:
            native(language, malformed, [10])
        except ReferenceError as exc:
            if message not in str(exc):
                raise
            continue
        raise ValueError(f"{language}: malformed result was accepted")


def measure(targets=TARGETS):
    records = []
    for case in examples():
        language = case["language"]
        if language not in targets:
            continue
        codes, inputs, expected = case["sources"], case["inputs"], case["expected"]
        units = [read(language, code) for code in codes]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"n": n, "op": ">="}) for n in (7, 8)]:
            raise ValueError(f"{language}: Bled failed to preserve both source constants")
        bled = [[plan.execute(value) for value in inputs] for plan in plans]
        observed = [native(language, code, inputs) for code in codes]
        if not same(bled, expected) or not same(observed, expected) or same(observed[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped variants disagree")
        records.append(dict(language=language, kind=KIND, source_runtime=runtime(language),
                            source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(records)} native threshold source languages matched")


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
