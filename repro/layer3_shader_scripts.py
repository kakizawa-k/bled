"""Run generated CPU observations for constant shaders using CPython and Node.js."""
import math
from pathlib import Path
import sys

from layer1 import cases
from layer2 import same
from layer3_domains import execute as execute_raw, runtime
from bled.ingest import read
from bled.ingest.export import export_unit
from bled.ingest.observe import Unsupported, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def execute(target, source, kind, inputs):
    values = execute_raw(target, source, kind, inputs)
    if not isinstance(values, list) or len(values) != len(inputs):
        raise ValueError("expected one shader observation per input")
    if kind == "invocations":
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("expected nonnegative integer invocation counts")
        return values

    # Node serializes integral Numbers as JSON integer tokens. A four-element
    # vector in this profile represents floats regardless of that encoding.
    allowed = (int, float) if target == "javascript" else (float,)
    results = []
    for count, vectors in zip(inputs, values, strict=True):
        if not isinstance(vectors, list) or len(vectors) != count:
            raise ValueError("expected one output vector per vertex or pixel")
        result = []
        for vector in vectors:
            if not isinstance(vector, list) or len(vector) != 4:
                raise ValueError("expected four vector components")
            if any(type(value) not in allowed or not math.isfinite(value) for value in vector):
                raise ValueError("expected finite numeric vector components")
            result.append([float(value) for value in vector])
        results.append(result)
    return results


def _observations():
    counts = [0, 1, 3, 256]
    position = [1.25, 1.25, 1.25, 1.25]
    pixel = [8.5, 0.0, 0.0, 1.0]
    yield "glsl", "1.25", counts, [[position] * n for n in counts], (repr(position), "[1.25, 1.25, 1.25, 0.0]")
    yield "hlsl", "8.5", counts, [[pixel] * n for n in counts], (repr(pixel), "[8.5, 1.0, 0.0, 1.0]")
    yield "wgsl", "9", counts, [0, 9, 27, 2304], ("x * 9", "x + 9")


def _reject(target, code, kind, data, before, after):
    changed = code.replace(before, after)
    if changed == code:
        raise ValueError(f"{target}: could not plant shader mutation {after!r}")
    try:
        execute(target, changed, kind, data)
    except ValueError:
        return
    raise ValueError(f"{target}: malformed shader observation escaped detection")


def controls():
    """Check alternate constants, bounds, and shape and component mutations."""
    fixtures = {row["id"]: row["source"] for row in cases()}
    for language, operand, data, expected, (before, after) in _observations():
        unit = read(language, fixtures[language].replace("~", operand))
        plan = lower(unit)
        if not same([plan.execute(x) for x in data], expected):
            raise ValueError(f"{language}: Bled shader observation changed")
        for target in ("python", "javascript"):
            code = export_unit(unit, target)
            if not same(execute(target, code, plan.kind, data), expected):
                raise ValueError(f"{language} -> {target}: wrong shader observation")
            changed = code.replace(before, after)
            if changed == code or same(execute(target, changed, plan.kind, data), expected):
                raise ValueError(f"{language} -> {target}: shader value mutation escaped detection")

            if language != "wgsl":
                lossy = read(language, fixtures[language].replace("~", "1.1"))
                try:
                    export_unit(lossy, target)
                except Unsupported:
                    pass
                else:
                    raise ValueError(f"{language} -> {target}: accepted coefficient that changes at float32")

            if target == "javascript" and language == "glsl":
                for result in ('[1.25, 1.25, 1.25]', '[1.25, 1.25, 1.25, "1.25"]',
                               '[1.25, 1.25, 1.25, null]', '[1.25, 1.25, 1.25, true]'):
                    _reject(target, code, plan.kind, [1], before, result)
            if language == "wgsl":
                _reject(target, code, plan.kind, [1], before, "x * 9.5")


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        controls()
        print("Shader observation controls exercised on CPython and Node.js")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker"],
                         4, 120, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
