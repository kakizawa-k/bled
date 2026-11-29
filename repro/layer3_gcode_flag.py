"""Evaluate bounded named-parameter comparisons in LinuxCNC's standalone interpreter."""
import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from bled.ingest import gcode_flag, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call
from layer3_evidence import digest, input_digest


@lru_cache(maxsize=1)
def runtime(target):
    if target != "gcode":
        raise ValueError(target)
    with TemporaryDirectory() as tmp:
        package = os.environ.get("BLED_LINUXCNC_DEB")
        command = (["dpkg-deb", "--field", package, "Version"] if package else
                   ["dpkg-query", "-W", "-f=${Version}", "linuxcnc-uspace"])
        value = call(command, Path(tmp))[0].strip()
    if not re.fullmatch(r"[0-9][0-9A-Za-z.+:~-]*", value):
        raise ReferenceError("missing LinuxCNC package version")
    return f"LinuxCNC rs274 {value} (standalone)"


def execute(target, source, kind, inputs):
    if target != "gcode" or kind not in ("predicate", "bounded-predicate"):
        raise ValueError("expected an RS274 integer flag")
    low, high = (-16, 15) if kind == "bounded-predicate" else (0, 2**31 - 1)
    if len(inputs) > 128 or any(type(x) is not int or not low <= x <= high for x in inputs):
        raise ValueError("outside the integer sample range")
    guard_input(source, 4096, "RS274 comparison")
    lines = []
    for x in inputs:
        lines.extend([f"#<amount> = {x}", "#<flag> = -1", source.strip(), "(debug,BLED_FLAG=#<flag>)"])
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "tools.tbl").touch()
        (work / "probe.ngc").write_text("\n".join([*lines, "M2", ""]), encoding="ascii")
        output, _ = call(["rs274", "-g", "-n", "2", "-t", "tools.tbl", "probe.ngc"], work)
    flags = re.findall(r'(?m)^\s*\d+\s+N[.\d]+\s+MESSAGE\("BLED_FLAG=([^"]+)"\)\s*$', output)
    if len(flags) != len(inputs) or any(value not in ("0.000000", "1.000000") for value in flags):
        raise ReferenceError("expected exactly one numeric zero or one per RS274 flag")
    return [value == "1.000000" for value in flags]


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language="gcode", kind="predicate", inputs=inputs, expected=expected,
                 sources=[gcode_flag.SOURCE.format(n) for n in (7, 8)])]


def controls():
    for kind, n, values in (("predicate", 2**31 - 1, [0, 2**31 - 2, 2**31 - 1]),
                            ("bounded-predicate", -15, [-16, -15, 15])):
        for op in (">=", ">"):
            plan = Plan(kind, {"op": op, "n": n})
            if not same(execute("gcode", gcode_flag.emit(plan, "gcode"), kind, values), [plan.execute(x) for x in values]):
                raise ValueError("RS274 lost the equality boundary")
    source = gcode_flag.SOURCE.format(9)
    if execute("gcode", source.replace("LE", "LT"), "predicate", [8,9,10]) != [False,False,True]:
        raise ValueError("RS274 ignored the strict comparison")
    for fault in ('#<other> = 1', '#<flag> = 2'):
        try:
            execute("gcode", fault, "predicate", [9])
        except ReferenceError:
            continue
        raise ValueError("incorrect result variable or non-Boolean value accepted")


def measure():
    example, = examples()
    texts, inputs = example["sources"], example["inputs"]
    units = [read("gcode", text) for text in texts]
    actual = [execute("gcode", text, "predicate", inputs) for text in texts]
    bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
    if not same(actual, bled) or not same(actual, example["expected"]) or same(*actual):
        raise ValueError("RS274 source, Bled and expected flags differ")
    controls()
    return [dict(language="gcode", kind="predicate", source_sha256=list(map(digest, texts)),
                 unit_sha256=list(map(input_digest, units)), inputs_sha256=input_digest(inputs),
                 source_runtime=runtime("gcode"), source_values=actual)]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", type=Path, required=True)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 180, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
