"""Measure original signed CUDA and Metal subtraction kernels on real devices."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import gpu_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import MissingReference, ReferenceError, reference
from layer3_evidence import digest, input_digest
from layer3_predicate_vendor_gpu import AFTER, BEFORE, LANES, runtime
from layer3_scalar_compiled import INT_RANGES


def sources(language):
    return [gpu_inputs.source(language, n) for n in (7, 8)]


def examples():
    inputs, expected = vectors("subtract")
    return [dict(language=lang, kind="subtract", sources=sources(lang), inputs=inputs, expected=expected)
            for lang in gpu_inputs.TARGETS]


def _launch(inputs):
    count = len(inputs)
    lo, hi = INT_RANGES["subtract"]
    if count > 4096 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError("expected at most 4096 signed subtraction inputs")
    groups = 1 + (count + LANES - 1) // LANES
    padding = groups * LANES - count + 1
    return dict(buffer=[count, BEFORE, *inputs, *([AFTER] * padding)], lanes=LANES, groups=groups)


def _run_batches(language, source, batches):
    guard_input(source, 4096, "GPU subtraction source")
    launches = [_launch(inputs) for inputs in batches]
    if language == "cuda":
        from layer2_nvrtc import execute

        result = execute(source, launches, single_block=False)
    elif language == "metal":
        if sys.platform != "darwin":
            raise MissingReference("Metal requires the macOS reference host")
        result = reference(language, source, "grid-store", launches)
    else:
        raise ValueError(f"unknown GPU source language: {language}")

    if type(result) is not list or len(result) != len(launches):
        raise ReferenceError(f"{language}: expected one buffer per dispatch")
    output = []
    for launch, observed in zip(launches, result, strict=True):
        initial = launch["buffer"]
        end = initial[0] + 2
        if (type(observed) is not list or len(observed) != len(initial)
                or not same(observed[:2], initial[:2]) or not same(observed[end:], initial[end:])):
            raise ReferenceError(f"{language}: kernel changed count, guards or padding")
        active = observed[2:end]
        if any(type(value) is not int or not -(2**31) <= value < 2**31 for value in active):
            raise ReferenceError(f"{language}: expected signed int32 results")
        output.append(active)
    return output


def native(language, source, inputs):
    """Run the original kernel with an independent count and guard layout."""
    return _run_batches(language, source, [inputs])[0]


def _assert_rejected(language, source):
    try:
        unit = read(language, source)
    except ValueError:
        return
    try:
        lower(unit)
    except Unsupported:
        return
    raise ValueError(f"{language}: the importer accepted a changed operation, layout or index")


def controls(targets=gpu_inputs.TARGETS):
    """Exercise signed extremes, dispatch boundaries and dataflow faults."""
    cap = gpu_inputs.MAX_DEDUCTION
    values = [-cap, -1, 0, 7, 8, 9, 10, cap, 22, -33, 0, 25, -cap, 3, 4, 5, 6, -8, cap]
    for language in targets:
        for n in (0, 9, cap):
            source = gpu_inputs.source(language, n)
            plan = lower(read(language, source))
            expected = [value - n for value in values]
            if plan != Plan("subtract", {"n": n}) or not same([plan.execute(x) for x in values], expected):
                raise ValueError(f"{language}: Bled lost the signed subtraction control")
            result = _run_batches(language, source, [[], values[:LANES], values])
            if not same(result, [[], expected[:LANES], expected]):
                raise ValueError(f"{language}: signed, empty or multigroup dispatch differs from the oracle")

        source = gpu_inputs.source(language, 9)
        changed = source.replace(" - 9;", " + 9;")
        if changed == source or not same(native(language, changed, [-1, 0, 8]), [8, 9, 17]):
            raise ValueError(f"{language}: the addition control did not change behavior")
        guard_mutant = source.replace("i + 2", "i + 1")
        try:
            native(language, guard_mutant, [-1, 0, 8])
        except ReferenceError as exc:
            if "changed count, guards or padding" not in str(exc):
                raise
        else:
            raise ValueError(f"{language}: an offset fault escaped the guard check")

        mutations = (
            changed,
            guard_mutant,
            source.replace("= words[i + 2]", "= words[i + 1]"),
            source.replace("words[0]", "words[1]"),
            source.replace("i + 2]", "i + 2][0]"),
            source.replace(" - 9;", " - -9;"),
            source.replace(" - 9;", f" - {cap + 1};"),
        )
        for mutant in mutations:
            if mutant == source:
                raise ValueError(f"{language}: could not plant a source fault")
            _assert_rejected(language, mutant)


def measure(targets=gpu_inputs.TARGETS):
    """Produce source receipts compatible with alternate source replay."""
    records = []
    for example in examples():
        language, kind = example["language"], example["kind"]
        if language not in targets:
            continue
        code, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, item) for item in code]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(kind, {"n": 7}), Plan(kind, {"n": 8})]:
            raise ValueError(f"{language}: did not retain both source literals")
        bled = [[plan.execute(x) for x in inputs] for plan in plans]
        observed = [native(language, item, inputs) for item in code]
        if not same(observed, expected) or not same(bled, expected) or same(observed[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped-source check differs")
        records.append(dict(language=language, kind=kind, source_runtime=runtime(language),
                            source_sha256=list(map(digest, code)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=gpu_inputs.TARGETS, required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native GPU subtraction sources matched")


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
