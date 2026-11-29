"""Observe relative X movement in pygcode's virtual machine. No hardware interface."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import gcode_increment as travel, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, version
from layer3_evidence import digest, input_digest


@lru_cache(maxsize=1)
def runtime(target):
    if target != "gcode":
        raise ValueError(target)
    with TemporaryDirectory() as tmp:
        return version(target, Path(tmp))


def execute(target, program, kind, inputs):
    from pygcode import Line, Machine

    if target != "gcode" or kind not in ("subtract", "counter"):
        raise ValueError("expected incremental travel")
    if len(inputs) > 128 or any(type(x) is not int or abs(x) > 2**30 for x in inputs):
        raise ValueError("expected bounded integer X coordinates")
    guard_input(program, 4096, "virtual X-axis move")
    blocks = [Line(line).block for line in program.splitlines()]
    result = []
    for x in inputs:
        machine = Machine()
        for cmd in ("G90 G21 G94", f"G0 X{x} Y-13 Z17"):
            machine.process_block(Line(cmd).block)
        for block in blocks:
            machine.process_block(block)
        if machine.pos.Y != -13 or machine.pos.Z != 17 or machine.mode.feed_rate.word.value != 120:
            raise ReferenceError("incremental move changed a guard axis or feed")
        position = machine.pos.X
        if int(position) != position:
            raise ReferenceError("expected an integral X position")
        result.append(int(position))
    return result


def examples():
    fixtures = []
    for kind, direction in (("subtract", -1), ("counter", 1)):
        inputs, oracle = vectors(kind)
        fixtures.append(dict(language="gcode", kind=kind, inputs=inputs, expected=oracle,
                             sources=[travel.SOURCE.format(direction * n) for n in (7, 8)]))
    return fixtures


def controls():
    for kind, sign in (("subtract", -1), ("counter", 1)):
        limit = travel.MAX_DISTANCE
        plan = Plan(kind, {"n": limit})
        xs = [-2**30, 0, 2**30]
        expected = [x + sign*limit for x in xs]
        original = travel.SOURCE.format(sign * limit)
        generated = travel.emit(plan, "gcode")
        if (lower(read("gcode", original)) != plan or lower(read("gcode", generated)) != plan
                or not same([plan.execute(x) for x in xs], expected)
                or not same(execute("gcode", original, kind, xs), expected)
                or not same(execute("gcode", generated, kind, xs), expected)):
            raise ValueError("incremental travel lost sign or coordinate precision")
        absolute = original.replace("G91", "G90")
        if execute("gcode", absolute, kind, xs) != [sign * limit] * len(xs):
            raise ValueError("absolute positioning mutation escaped detection")
        for bad in (absolute, original.replace("G1 X", "G1 X\n"), original.replace(" F120", "\nF120")):
            try:
                lower(read("gcode", bad))
            except ValueError:
                continue
            raise ValueError("an absolute move or a broken machine block lowered as incremental travel")


def measure():
    records = []
    for case in examples():
        texts, kind, inputs = case["sources"], case["kind"], case["inputs"]
        units = [read("gcode", text) for text in texts]
        observed = [execute("gcode", text, kind, inputs) for text in texts]
        bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
        if not same(observed, case["expected"]) or not same(observed, bled) or same(*observed):
            raise ValueError(f"G-code {kind}: coordinate observations differ")
        records.append(dict(language="gcode", kind=kind, source_runtime=runtime("gcode"),
                            source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    controls()
    return records


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", type=Path, required=True)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 180, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
