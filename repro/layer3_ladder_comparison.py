"""Compile a PLCopen DINT comparison with Beremiz, MatIEC and the native C compiler."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import ladder_comparison as ladder
from bled.ingest import read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_industrial import _compile_st
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


@lru_cache(maxsize=1)
def runtime(target):
    if target != "ladder":
        raise ValueError(target)
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def execute(target, text, kind, inputs):
    if target != "ladder" or kind not in ladder.KINDS:
        raise ValueError((target, kind))
    lo, hi = (-16, 15) if kind == "bounded-predicate" else (0, ladder.MAX_AMOUNT)
    if len(inputs) > 128 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError("expected integer amounts in the Ladder observation range")
    guard_input(text, 16_384, "PLCopen comparator")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "rung.xml").write_text(text, encoding="utf-8")
        call(["xvfb-run", "-a", "/usr/bin/python3", Path(__file__).with_name("layer2_beremiz.py")], work)
        samples = [f'printf("%d\\n", (int)___FREEFEE(1, NULL, {value}));' for value in inputs]
        results = _compile_st(work, call, samples)
    if len(results) != len(inputs):
        raise ReferenceError("expected one compiled coil state per DINT input")
    return results


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language="ladder", kind="predicate", sources=[ladder.source(n) for n in (7, 8)],
                 inputs=inputs, expected=expected)]


def controls():
    for kind, n, inputs in (("predicate", 0, [0, 1]), ("predicate", ladder.MAX_AMOUNT, [0, 32768, 65536, ladder.MAX_AMOUNT - 1, ladder.MAX_AMOUNT]),
                            ("bounded-predicate", -15, [-16, -15, -14, 15])):
        for op in (">", ">="):
            plan = Plan(kind, {"n": n, "op": op})
            values = execute("ladder", ladder.emit(plan, "ladder"), kind, inputs)
            if not same(values, [plan.execute(x) for x in inputs]):
                raise ValueError("compiled Ladder block lost comparison width or strictness")
    src = ladder.source(9)
    strict = src.replace('typeName="LE"', 'typeName="LT"')
    swapped = src.replace('refLocalId="2"', 'refLocalId="3"', 1)
    if execute("ladder", strict, "predicate", [8, 9, 10]) != [False, False, True]:
        raise ValueError("strict Ladder comparator mutant did not affect equality")
    if execute("ladder", swapped, "predicate", [8, 9, 10]) != [True, True, True]:
        raise ValueError("rewired Ladder comparator did not compare the input to itself")
    if lower(read("ladder", strict)) != Plan("predicate", {"op": ">", "n": 9}):
        raise ValueError("lost the strict Ladder source operator")
    for non_ladder in (src.replace("<LD>", "<FBD>").replace("</LD>", "</FBD>"),
                       f'<project xmlns="{ladder.PLC}"/>'):
        try:
            read("ladder", non_ladder)
        except ValueError:
            continue
        raise ValueError("accepted a PLCopen project without a Ladder body")
    for fault in (swapped, src.replace("<DINT/>", "<INT/>"), src.replace("typeName=\"LE\"", "typeName=\"LT_BAD\""),
                  src.replace('<variable>FreeFee</variable>', '<variable>Other</variable>')):
        try:
            lower(read("ladder", fault))
        except Unsupported:
            continue
        raise ValueError("importer accepted a changed PLC type, block, coil or input connection")


def measure():
    fixture, = examples()
    texts, inputs = fixture["sources"], fixture["inputs"]
    units = [read("ladder", text) for text in texts]
    actual = [execute("ladder", text, "predicate", inputs) for text in texts]
    if (not same(actual, fixture["expected"]) or same(*actual)
            or not same(actual, [[lower(unit).execute(x) for x in inputs] for unit in units])):
        raise ValueError("compiled source Ladder, Bled and expected coil states disagree")
    # Exercise the original LE graph with a DINT_MAX literal as well as the emitted GE graph.
    edge = ladder.MAX_AMOUNT
    if execute("ladder", ladder.source(edge), "predicate", [edge - 1, edge]) != [False, True]:
        raise ValueError("original Ladder comparison lost DINT precision")
    controls()
    return [dict(language="ladder", kind="predicate", source_runtime=runtime("ladder"),
                 source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=actual)]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        outcome = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                             4, 240, cwd=str(Path.cwd()))
        print(outcome.stdout, end="")
        print(outcome.stderr, end="", file=sys.stderr)
        sys.exit(outcome.returncode)
