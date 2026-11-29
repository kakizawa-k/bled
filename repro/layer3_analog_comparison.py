"""Compile a voltage comparator and measure its electrical output in a SPICE operating point."""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import analog_comparison as analog, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


@lru_cache(maxsize=1)
def runtime(target):
    if target != "verilogams":
        raise ValueError(target)
    with TemporaryDirectory() as tmp:
        return version(target, Path(tmp))


def execute(target, text, kind, inputs):
    if target != "verilogams" or kind not in ("predicate", "bounded-predicate"):
        raise ValueError("expected an electrical comparison")
    lo, hi = (-16, 15) if kind == "bounded-predicate" else (0, 2**31 - 1)
    if not 1 <= len(inputs) <= 128 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError("analog sample outside the integer observation domain")
    guard_input(text, 4096, "analog comparator")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "sensor.va").write_text('`include "disciplines.vams"\nmodule sensor(sample,flag,ref);\n'
                                         'inout sample,flag,ref; electrical sample,flag,ref;\n'
                                         + text + "\nendmodule\n", encoding="ascii")
        call(["openvaf-r", "sensor.va", "-o", "sensor.osdi"], work)
        circuit = ["Sample voltage and observe the comparator output"]
        for i, x in enumerate(inputs):
            circuit.extend([f"V{i} in{i} 0 DC {x / analog.SCALE:.17g}", f"N{i} in{i} out{i} 0 detector",
                            f"R{i} out{i} 0 1meg"])
        nodes = " ".join(f"v(in{i}) v(out{i})" for i in range(len(inputs)))
        circuit.extend([".model detector sensor", ".control", f"pre_osdi {work}/sensor.osdi", "op",
                        "set numdgt=17", "set wr_singlescale", f"wrdata observed.dat {nodes}",
                        "quit", ".endc", ".end"])
        (work / "probe.cir").write_text("\n".join(circuit) + "\n", encoding="ascii")
        call(["ngspice", "-b", "probe.cir"], work)
        lines = (work / "observed.dat").read_text().splitlines()
    if len(lines) != 1:
        raise ReferenceError("expected one analog operating point")
    fields = list(map(float, lines[0].split()))
    if len(fields) != 1 + 2 * len(inputs):
        raise ReferenceError("incomplete voltage readback")
    result = []
    for x, applied, out in zip(inputs, fields[1::2], fields[2::2], strict=True):
        if not math.isclose(applied, x / analog.SCALE, rel_tol=0, abs_tol=1e-13):
            raise ReferenceError("analog source voltage differs from the requested sample")
        if not any(math.isclose(out, rail, abs_tol=1e-9, rel_tol=0) for rail in (0, 1)):
            raise ReferenceError("comparator output is outside the two measured voltage levels")
        result.append(out > 0.5)
    return result


def examples():
    inputs, oracle = vectors("predicate")
    return [dict(language="verilogams", kind="predicate", sources=[analog.ORIGINAL.format(n) for n in (7, 8)],
                 inputs=inputs, expected=oracle)]


def controls():
    for kind, n, xs in (("predicate", 2**31-1, [0, 2**31-2, 2**31-1]), ("bounded-predicate", -15, [-16, -15, -14])):
        for op in (">=", ">"):
            plan = Plan(kind, {"n": n, "op": op})
            code = analog.emit(plan, "verilogams")
            if not same(execute("verilogams", code, kind, xs), [plan.execute(x) for x in xs]):
                raise ValueError("voltage comparator lost signedness, strictness or resolution")
    text = analog.ORIGINAL.format(9)
    if execute("verilogams", text.replace("- 0.5", "+ 0.5"), "predicate", [8, 9, 10]) != [False, False, True]:
        raise ValueError("strict analog comparison mutation was not observed")
    bad = text.replace("? 1.0", "? 0.75")
    try:
        execute("verilogams", bad, "predicate", [9])
    except ReferenceError:
        return
    raise ValueError("intermediate output voltage accepted as a Boolean rail")


def measure():
    example, = examples()
    texts, inputs = example["sources"], example["inputs"]
    units = [read("verilogams", text) for text in texts]
    actual = [execute("verilogams", text, "predicate", inputs) for text in texts]
    bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
    if not same(actual, bled) or not same(actual, example["expected"]) or same(*actual):
        raise ValueError("original analog output, Bled or expected values differ")
    controls()
    return [dict(language="verilogams", kind="predicate", source_runtime=runtime("verilogams"),
                 source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=actual)]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 180, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
