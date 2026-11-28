"""Measure original OpenCL and WebGPU signed subtraction on guarded buffers."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import compute_inputs, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_evidence import digest, input_digest
from layer3_gpu_inputs import _assert_rejected
from layer3_predicate_gpu import LANES, _opencl, _wgsl, runtime


TARGETS = compute_inputs.TARGETS
KIND = "subtract"
CAP = 2**30
SENTINEL = 2**31 - 1  # Greater than every valid signed subtraction result.


def examples():
    """Describe the two original native sources and their fixed signed observations."""
    inputs, expected = vectors(KIND)
    return [dict(language=lang, kind=KIND, inputs=inputs, expected=expected,
                 sources=[compute_inputs.source(lang, n) for n in (7, 8)]) for lang in TARGETS]


def native(language, source, inputs):
    """Dispatch the unmodified kernel and decode exact signed int32 output words."""
    guard_input(source, 4096, "compute subtraction source")
    count = len(inputs)
    if count > 4096 or any(type(x) is not int or not -CAP <= x <= CAP for x in inputs):
        raise ValueError("expected at most 4096 bounded signed integer inputs")
    drivers = {"opencl": _opencl, "wgsl": _wgsl}
    if language not in drivers:
        raise ValueError(f"unknown compute source language {language}")

    groups = 1 + (count + LANES - 1) // LANES
    capacity = groups * LANES
    amounts = list(inputs) + [-CAP] * (capacity - count)
    initial = [SENTINEL] * (capacity + 2)
    output = drivers[language](source, amounts, initial, count, groups)
    if (type(output) is not list or len(output) != len(initial) or output[0] != SENTINEL
            or output[count + 1:] != initial[count + 1:]):
        raise ReferenceError(f"{language}: kernel changed a guard or padding element")
    active = output[1:count + 1]
    if any(type(word) is not int or not 0 <= word < 2**32 or word == SENTINEL for word in active):
        raise ReferenceError(f"{language}: expected a written int32 result per input")
    return [word if word < 2**31 else word - 2**32 for word in active]


def controls(targets=TARGETS):
    """Detect widened launches, altered dataflow, and wrong signed arithmetic."""
    values = [-CAP, -1, 0, 8, 9, 10, CAP, -5, CAP, 0, -17, 9, 12, -19, 3, CAP, -CAP, 1, 2]
    for language in targets:
        for deduction in (0, 9, compute_inputs.MAX_DEDUCTION):
            source = compute_inputs.source(language, deduction)
            plan = lower(read(language, source))
            expected = [value - deduction for value in values]
            if plan != Plan(KIND, {"n": deduction}) or not same([plan.execute(x) for x in values], expected):
                raise ValueError(f"{language}: Bled lost the signed subtraction control")
            for batch, want in (([], []), (values[:LANES], expected[:LANES]), (values, expected)):
                if not same(native(language, source, batch), want):
                    raise ValueError(f"{language}: wrong signed, empty, or multigroup dispatch result")

        source = compute_inputs.source(language, 9)
        addition = source.replace(" - 9", " + 9")
        if not same(native(language, addition, [-1, 0, 8]), [8, 9, 17]):
            raise ValueError(f"{language}: addition control did not change native behavior")
        guard_faults = (source.replace("i + 1u", "i + 0u"), source.replace("i < count", "i <= count"))
        for fault in guard_faults:
            try:
                native(language, fault, [-1, 0, 8])
            except ReferenceError as exc:
                if "guard or padding" not in str(exc):
                    raise
                continue
            raise ValueError(f"{language}: write into a guard escaped the native check")

        workgroup_fault = (source.replace("size(8,", "size(4,") if language == "opencl"
                           else source.replace("workgroup_size(8)", "workgroup_size(4)"))
        mutants = (addition, *guard_faults, workgroup_fault, source.replace("amounts[i]", "amounts[0]"),
                   source.replace(" - 9", " - -9"), source.replace(" - 9", f" - {compute_inputs.MAX_DEDUCTION + 1}"))
        for changed in mutants:
            if changed == source:
                raise ValueError(f"{language}: could not plant a changed kernel")
            _assert_rejected(language, changed)


def measure(targets=TARGETS):
    """Collect native source receipts without calling any destination writer."""
    records = []
    for example in examples():
        language = example["language"]
        if language not in targets:
            continue
        codes, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, code) for code in codes]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"n": 7}), Plan(KIND, {"n": 8})]:
            raise ValueError(f"{language}: both kernel literals must survive lowering")
        bled = [[plan.execute(value) for value in inputs] for plan in plans]
        observed = [native(language, code, inputs) for code in codes]
        if not same(observed, expected) or not same(bled, expected) or same(observed[0], observed[1]):
            raise ValueError(f"{language}: source, Bled, or fixed vectors disagree")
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
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native compute sources matched")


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
