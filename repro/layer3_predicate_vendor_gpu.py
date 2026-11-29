"""Run generated predicates on real Metal and CUDA compute devices."""

import argparse
from functools import lru_cache
from importlib.metadata import PackageNotFoundError
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import read
from bled.ingest.observe import Plan, lower
from bled.ingest.predicate_vendor_gpu import MAX_AMOUNT, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import MissingReference, ReferenceError, call, reference, version


LANES = 8
BEFORE = -1537228673
AFTER = -1515870811


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    if target == "metal":
        with TemporaryDirectory() as folder:
            return version(target, Path(folder))
    if target != "cuda":
        raise ValueError(f"unknown vendor GPU target {target}")
    from layer2_nvrtc import engine_version

    try:
        return engine_version()
    except (ImportError, PackageNotFoundError, OSError) as exc:
        raise MissingReference("NVIDIA NVRTC, CuPy and a CUDA device") from exc


def _launch(inputs):
    count = len(inputs)
    if count > 4096 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 4096 nonnegative int32 amounts")
    # Even an empty domain and an exact group multiple launch threads on padding.
    groups = 1 + (count + LANES - 1) // LANES
    padding = groups * LANES - count + 1
    return dict(buffer=[count, BEFORE, *inputs, *([AFTER] * padding)], lanes=LANES, groups=groups)


def _run_batches(target, source, inputs):
    guard_input(source, 4096, "vendor GPU predicate source")
    data = [_launch(values) for values in inputs]
    if target == "metal":
        if sys.platform != "darwin":
            raise MissingReference("Metal requires the macOS reference host")
        output = reference(target, source, "grid-store", data)
    elif target == "cuda":
        from layer2_nvrtc import execute

        output = execute(source, data, single_block=False)
    else:
        raise ValueError(f"unknown vendor GPU target {target}")

    if type(output) is not list or len(output) != len(data):
        raise ReferenceError(f"{target}: expected one buffer for every dispatch")
    observations = []
    for launched, observed in zip(data, output, strict=True):
        original = launched["buffer"]
        count = original[0]
        end = count + 2
        if (type(observed) is not list or len(observed) != len(original)
                or not same(observed[:2], original[:2]) or not same(observed[end:], original[end:])):
            raise ReferenceError(f"{target}: kernel changed the count, a guard or padding")
        active = observed[2:end]
        if any(type(x) is not int or x not in (0, 1) for x in active):
            raise ReferenceError(f"{target}: expected one canonical int32 Boolean per amount")
        observations.append([x == 1 for x in active])
    return observations


def run(target, source, inputs):
    """Execute the emitted kernel and check every result and guard word."""
    return _run_batches(target, source, [inputs])[0]


def controls(targets=TARGETS):
    """Exercise empty, exact and partial groups, Int32 limits, and faults."""
    strict = lower(read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }"))
    amounts = [0, 8, 9, 10, MAX_AMOUNT, 7, 6, 9, 11, 9, 8, 0, MAX_AMOUNT, 9, 10, 9, 9, 3, 10]
    expected = [False, False, False, True, True, False, False, False, True, False,
                False, False, True, False, True, False, False, False, True]
    inclusive = [False, False, True, True, True, False, False, True, True, True,
                 False, False, True, True, True, True, True, False, True]
    if not same([strict.execute(amount) for amount in amounts], expected):
        raise ValueError("Bled lost the independent threshold oracle")

    for target in targets:
        source = emit(strict, target)
        actual = _run_batches(target, source, [[], amounts[:LANES], amounts])
        if not same(actual, [[], expected[:LANES], expected]):
            raise ValueError(f"{target}: incorrect empty, exact or partial group results")
        for before, after in ((" > 9", " >= 9"), (" > 9", " > 8")):
            changed = source.replace(before, after)
            if changed == source or not same(run(target, changed, amounts), inclusive):
                raise ValueError(f"{target}: comparison fault escaped detection")
        for op, wanted in ((">", [False, False]), (">=", [False, True])):
            maximum = emit(Plan("predicate", {"op": op, "n": MAX_AMOUNT}), target)
            if not same(run(target, maximum, [MAX_AMOUNT - 1, MAX_AMOUNT]), wanted):
                raise ValueError(f"{target}: incorrect comparison at Int32 maximum")

        changes = (("? 1 : 0", "? 2 : 0"), ("i < count", "i <= count"), ("i + 2u", "i + 1u"),
                   ("i < count", "i < count && i < 8u"))
        for before, after in changes:
            changed = source.replace(before, after)
            if changed == source:
                raise ValueError(f"{target}: could not plant {after!r} fault")
            try:
                run(target, changed, amounts)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: {after!r} fault escaped detection")


def main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    records = []
    for target in dict.fromkeys(args.targets):
        targets = (target,)
        records.extend(seed("predicate-" + target, ("predicate",), targets, emit,
                            lambda dest, source, kind, inputs: run(dest, source, inputs),
                            runtime, lambda: controls(targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(records)} real GPU predicate target program pairs matched")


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
