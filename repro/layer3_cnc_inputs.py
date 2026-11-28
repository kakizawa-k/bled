"""Compile the original Rust move model and compare coordinates offline."""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import cnc_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


DRIVER = """use std::io::{self, BufRead};
mod unit;
use unit::{horizontal_move, Mode};

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.expect("read move input");
        let mut fields = line.split_whitespace();
        let mode = match fields.next() {
            Some("G90") => Mode::G90,
            Some("G91") => Mode::G91,
            _ => panic!("expected G90 or G91"),
        };
        let x: i32 = fields.next().expect("missing X").parse().expect("expected an i32 X");
        let y: i32 = fields.next().expect("missing Y").parse().expect("expected an i32 Y");
        assert!(fields.next().is_none(), "unexpected move input");
        let (next_x, next_y, feed) = horizontal_move(mode, x, y);
        println!("{x} {y} {next_x} {next_y} {feed}");
    }
}
"""


def examples():
    inputs, expected = vectors("move")
    return [dict(language="rust", kind="move", sources=[cnc_inputs.source(7), cnc_inputs.source(8)],
                 inputs=inputs, expected=expected)]


@lru_cache(maxsize=1)
def runtime(language):
    if language not in cnc_inputs.TARGETS:
        raise ValueError(f"unknown CNC model language {language}")
    with TemporaryDirectory() as folder:
        return version(language, Path(folder))


def native(language, source, inputs):
    """Bind initial positions independently and collect the typed Rust result."""
    if language not in cnc_inputs.TARGETS:
        raise ValueError(f"unknown CNC model source language {language}")
    guard_input(source, 4096, "Rust move source")
    if len(inputs) > 256:
        raise ValueError("expected at most 256 move observations")
    cap = cnc_inputs.MAX_COORDINATE
    for row in inputs:
        if (type(row) is not dict or row.keys() != {"mode", "x", "y"} or row["mode"] not in ("G90", "G91")
                or any(type(row[key]) is not int or not -cap <= row[key] <= cap for key in ("x", "y"))):
            raise ValueError("expected G90 or G91 with bounded signed X and Y coordinates")
    wire = "".join(f"{row['mode']} {row['x']} {row['y']}\n" for row in inputs)
    guard_input(wire, 16_384, "Rust move inputs")
    with TemporaryDirectory() as folder:
        work = Path(folder)
        executable = work / "driver.exe"
        (work / "unit.rs").write_bytes(source.encode("utf-8"))
        (work / "driver.rs").write_text(DRIVER, encoding="ascii")
        call(["rustc", "--edition=2021", "-C", "overflow-checks=yes", "driver.rs", "-o", executable], work)
        observed, _ = call([executable], work, wire)
    lines = observed.splitlines()
    if len(lines) != len(inputs):
        raise ReferenceError("Rust: expected one final position per initial position")
    values = []
    for line, row in zip(lines, inputs, strict=True):
        try:
            words = list(map(int, line.split()))
        except ValueError as exc:
            raise ReferenceError("Rust: expected integer coordinates and feed") from exc
        if len(words) != 5 or words[:2] != [row["x"], row["y"]]:
            raise ReferenceError("Rust: expected unchanged initial coordinates and a complete move result")
        values.append(words[2:])
    return values


def controls():
    """Discriminate the two modes, coordinate roles, and fixed feed."""
    cap = cnc_inputs.MAX_COORDINATE
    signed = [dict(mode="G90", x=-cap, y=cap), dict(mode="G91", x=-cap, y=-1),
              dict(mode="G91", x=cap, y=-cap)]
    for n, expected in ((9, [[9, cap, 120], [9 - cap, -1, 120], [cap + 9, -cap, 120]]),
                        (cnc_inputs.MAX_OFFSET, [[cap - 1, cap, 120], [-1, -1, 120], [2**31 - 1, -cap, 120]])):
        source = cnc_inputs.source(n)
        plan = lower(read("rust", source))
        if plan != Plan("move", {"n": n, "feed": 120}) or not same([plan.execute(x) for x in signed], expected):
            raise ValueError("Rust: Bled lost the third or bounded move result")
        if not same(native("rust", source, signed), expected):
            raise ValueError("Rust: native signed moves differ from the oracle")

    data, expected = vectors("move")
    baseline = cnc_inputs.source(9)
    normal = [[9, -2, 120], [2, 3, 120]]
    if not same(native("rust", baseline, data), normal) or same(normal, expected[0]) or same(normal, expected[1]):
        raise ValueError("Rust: the third literal failed to change both observations")
    mutations = (
        (baseline.replace("x + commanded_x", "y + commanded_x"), [[9, -2, 120], [12, 3, 120]]),
        (baseline.replace("(next_x, y, 120)", "(next_x, y, 121)"), [[9, -2, 121], [2, 3, 121]]),
        (baseline.replace("(next_x, y, 120)", "(y, next_x, 120)"), [[-2, 9, 120], [3, 2, 120]]),
    )
    for mutated, wanted in mutations:
        if mutated == baseline or not same(native("rust", mutated, data), wanted):
            raise ValueError("Rust: a relative-base, feed or axis mutation failed to change the native results")
        unit = read("rust", mutated)
        try:
            lower(unit)
        except Unsupported:
            continue
        raise ValueError("Rust: importer accepted a relative-base, feed or axis fault")


def measure():
    """Create a source receipt independent of all generated target programs."""
    example, = examples()
    language, kind = example["language"], example["kind"]
    code, inputs, expected = example["sources"], example["inputs"], example["expected"]
    units = [read(language, item) for item in code]
    plans = [lower(unit) for unit in units]
    if plans != [Plan(kind, {"n": n, "feed": 120}) for n in (7, 8)]:
        raise ValueError("Rust: did not retain both commanded X values and the fixed feed")
    bled = [[plan.execute(x) for x in inputs] for plan in plans]
    observed = [native(language, item, inputs) for item in code]
    if not same(observed, expected) or not same(bled, expected) or same(observed[::-1], expected):
        raise ValueError("Rust: source, Bled, oracle or swapped-source check differs")
    controls()
    return [dict(language=language, kind=kind, source_runtime=runtime(language),
                 source_sha256=list(map(digest, code)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=observed)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure()
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Rust CNC move source and signed coordinate controls matched")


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
